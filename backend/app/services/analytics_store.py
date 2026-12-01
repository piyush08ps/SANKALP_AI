"""
In-Memory Analytics Store + DB Synchronization + RBAC Scoping Service.
Loads synthetic dataset if missing, runs the 11-stage ML pipeline, merges persisted
recommendation review statuses, officer feedback, and tracked interventions, and
enforces department/district RBAC data boundaries.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.config import PII_HASH_SALT, SYNTHETIC_CSV_PATH
from app.db import (
    InterventionRecord,
    OfficerFeedbackRecord,
    RecommendationStateRecord,
)
from app.pipeline.cleaner import hash_citizen_identifier, scrub_pii
from app.pipeline.duplicate_detector import haversine_km
from app.pipeline.impact_tracker import compute_intervention_impact
from app.pipeline.nlp_engine import detect_language, normalize_bilingual_text
from app.pipeline.orchestrator import PipelineArtifacts, run_full_pipeline
from app.security import AuthUser
from scripts.generate_synthetic_data import generate_synthetic_dataset


class AnalyticsStore:
    def __init__(self) -> None:
        self.artifacts: Optional[PipelineArtifacts] = None

    def ensure_loaded(self, db: Optional[Session] = None) -> PipelineArtifacts:
        if self.artifacts is None:
            self.reload(db=db)
        assert self.artifacts is not None
        return self.artifacts

    def reload(self, db: Optional[Session] = None) -> PipelineArtifacts:
        if not SYNTHETIC_CSV_PATH.exists():
            generate_synthetic_dataset(SYNTHETIC_CSV_PATH)
        self.artifacts = run_full_pipeline(SYNTHETIC_CSV_PATH)

        if db is not None:
            # Ensure initial seeded interventions exist in DB if empty
            existing_int_count = db.query(InterventionRecord).count()
            if existing_int_count == 0:
                for item in self.artifacts.interventions:
                    db.add(
                        InterventionRecord(
                            intervention_id=item["intervention_id"],
                            recommendation_id=item.get("recommendation_id"),
                            district_name=item["district_name"],
                            block_name=item.get("block_name"),
                            department_code=item["department_code"],
                            title=item["title"],
                            action_taken=item["action_taken"],
                            start_date=item["start_date"],
                            evaluation_date=item.get("evaluation_date"),
                            baseline_weekly_vol=float(item["baseline_weekly_vol"]),
                            baseline_repeat_pct=float(item["baseline_repeat_pct"]),
                            verified_by_username="system_seed",
                        )
                    )
                db.commit()
        return self.artifacts

    def _scope_df(self, df: pd.DataFrame, user: AuthUser) -> pd.DataFrame:
        scoped = df
        if user.role == "DEPT_OFFICER" and user.department_code:
            scoped = scoped[scoped["department_code"] == user.department_code]
        elif user.role == "DISTRICT_COLLECTOR" and user.district_name:
            scoped = scoped[scoped["district_name"] == user.district_name]
        return scoped

    def _matches_user_scope(self, item: Dict[str, Any], user: AuthUser) -> bool:
        if user.role == "DEPT_OFFICER" and user.department_code:
            return item.get("department_code") == user.department_code
        if user.role == "DISTRICT_COLLECTOR" and user.district_name:
            return (
                item.get("district_name") == user.district_name
                or item.get("primary_district") == user.district_name
            )
        return True

    def get_dashboard_overview(self, user: AuthUser, db: Session) -> Dict[str, Any]:
        art = self.ensure_loaded(db)
        df = self._scope_df(art.df, user)

        total = int(len(df))
        repeat_cnt = int(df["is_repeat_grievance"].astype(bool).sum()) if total else 0
        repeat_rate = round((repeat_cnt / total) * 100, 1) if total else 0.0
        dup_cnt = int(df["duplicate_group_id"].notna().sum()) if total else 0

        alerts = [a for a in art.alerts if self._matches_user_scope(a, user)]
        clusters = [c for c in art.clusters if self._matches_user_scope(c, user)]
        hotspots = [h for h in art.hotspots if self._matches_user_scope(h, user)]
        recs = self.get_recommendations(user, db)
        interventions = self.get_interventions(user, db)

        # Weekly time series (last 12 weeks)
        work = df.copy()
        work["created_dt"] = pd.to_datetime(work["created_at"])
        weekly_counts: List[Dict[str, Any]] = []
        if total > 0:
            work["week_start"] = work["created_dt"].dt.to_period("W").apply(lambda p: p.start_time.strftime("%Y-%m-%d"))
            grp = (
                work.groupby("week_start", as_index=False)
                .agg(
                    total=("grievance_id", "count"),
                    repeats=("is_repeat_grievance", lambda s: int(pd.Series(s).astype(bool).sum())),
                )
                .sort_values("week_start")
                .tail(14)
            )
            weekly_counts = grp.to_dict(orient="records")

        dept_breakdown = (
            df.groupby("department_code", as_index=False)
            .agg(
                total=("grievance_id", "count"),
                repeats=("is_repeat_grievance", lambda s: int(pd.Series(s).astype(bool).sum())),
            )
            .sort_values("total", ascending=False)
            .to_dict(orient="records")
            if total > 0
            else []
        )

        lang_breakdown = (
            df["language_detected"].value_counts().to_dict() if total > 0 else {}
        )

        return {
            "data_disclaimer": (
                "SYNTHETIC / DE-IDENTIFIED DEMONSTRATION DATA ONLY — NOT REAL GOVERNMENT STATISTICS. "
                "Advisory preventive analytics only; no automated adverse action against citizens or officers."
            ),
            "scope": {
                "role": user.role,
                "department_code": user.department_code,
                "district_name": user.district_name,
            },
            "kpis": {
                "total_grievances": total,
                "repeat_grievances": repeat_cnt,
                "repeat_rate_pct": repeat_rate,
                "semantic_duplicates_linked": dup_cnt,
                "active_root_cause_clusters": len(clusters),
                "critical_hotspots": sum(1 for h in hotspots if h["hotspot_tier"] == "CRITICAL"),
                "predictive_alerts_active": len(alerts),
                "pending_recommendations": sum(1 for r in recs if r["status"] == "PENDING_REVIEW"),
                "tracked_interventions": len(interventions),
                "pii_records_scrubbed": art.pii_scrubbed_records,
                "pii_tokens_masked": art.pii_total_tokens_masked,
            },
            "model_metrics": art.classifier_metrics,
            "weekly_trend": weekly_counts,
            "department_breakdown": dept_breakdown,
            "language_breakdown": lang_breakdown,
            "last_pipeline_run": art.last_run_at,
        }

    def get_grievances(
        self,
        user: AuthUser,
        department: Optional[str] = None,
        district: Optional[str] = None,
        repeat_only: bool = False,
        urgency: Optional[str] = None,
        status_filter: Optional[str] = None,
        language: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 80,
    ) -> List[Dict[str, Any]]:
        art = self.ensure_loaded()
        df = self._scope_df(art.df, user)
        if department:
            df = df[df["department_code"] == department]
        if district:
            df = df[df["district_name"] == district]
        if repeat_only:
            df = df[df["is_repeat_grievance"].astype(bool)]
        if urgency:
            df = df[df["urgency_level"] == urgency]
        if status_filter:
            df = df[df["status"] == status_filter]
        if language:
            df = df[df["language_detected"] == language]
        if search and search.strip():
            q = search.strip().lower()
            search_cols = [
                "grievance_id",
                "raw_text_redacted",
                "district_name",
                "block_name",
                "ward_or_village",
                "category",
                "sub_category",
            ]
            mask = pd.Series(False, index=df.index)
            for col in search_cols:
                if col in df.columns:
                    mask = mask | df[col].astype(str).str.lower().str.contains(q, regex=False, na=False)
            df = df[mask]

        cols = [
            "grievance_id", "citizen_token_hash", "created_at", "district_name",
            "block_name", "ward_or_village", "channel", "language_detected",
            "raw_text_redacted", "pii_redaction_count", "department_code",
            "predicted_dept", "dept_confidence", "category", "sub_category",
            "urgency_level", "status", "is_repeat_grievance", "repeat_count",
            "reopen_count", "duplicate_group_id", "duplicate_score", "cluster_id",
            "classification_explanation", "is_synthetic",
        ]
        subset = df.sort_values("created_at", ascending=False).head(limit)[cols]
        return subset.fillna("").to_dict(orient="records")

    def get_recommendations(self, user: AuthUser, db: Session) -> List[Dict[str, Any]]:
        art = self.ensure_loaded(db)
        states = {
            r.recommendation_id: r.status
            for r in db.query(RecommendationStateRecord).all()
        }
        feedbacks = db.query(OfficerFeedbackRecord).order_by(OfficerFeedbackRecord.submitted_at.desc()).all()
        fb_by_rec: Dict[str, List[Dict[str, Any]]] = {}
        for fb in feedbacks:
            fb_by_rec.setdefault(fb.recommendation_id, []).append({
                "feedback_id": fb.feedback_id,
                "officer_username": fb.officer_username,
                "officer_role": fb.officer_role,
                "decision": fb.decision,
                "usefulness_rating": fb.usefulness_rating,
                "root_cause_accurate": fb.root_cause_accurate,
                "officer_notes": fb.officer_notes,
                "modified_action": fb.modified_action,
                "submitted_at": fb.submitted_at.isoformat() if fb.submitted_at else None,
            })

        out: List[Dict[str, Any]] = []
        for rec in art.recommendations:
            if not self._matches_user_scope(rec, user):
                continue
            item = dict(rec)
            rid = item["recommendation_id"]
            item["status"] = states.get(rid, item["status"])
            item["feedback_history"] = fb_by_rec.get(rid, [])
            out.append(item)
        return out

    def get_interventions(self, user: AuthUser, db: Session) -> List[Dict[str, Any]]:
        art = self.ensure_loaded(db)
        rows = db.query(InterventionRecord).order_by(InterventionRecord.start_date.desc()).all()
        items: List[Dict[str, Any]] = []
        for r in rows:
            base = {
                "intervention_id": r.intervention_id,
                "recommendation_id": r.recommendation_id,
                "district_name": r.district_name,
                "block_name": r.block_name,
                "department_code": r.department_code,
                "title": r.title,
                "action_taken": r.action_taken,
                "start_date": r.start_date,
                "evaluation_date": r.evaluation_date or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                "baseline_weekly_vol": r.baseline_weekly_vol,
                "baseline_repeat_pct": r.baseline_repeat_pct,
                "verified_by_username": r.verified_by_username,
            }
            if not self._matches_user_scope(base, user):
                continue
            evaluated = compute_intervention_impact(art.df, base)
            items.append(evaluated)
        return items

    def analyze_single_grievance(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        art = self.ensure_loaded()
        clean_res = scrub_pii(payload["raw_text"])
        lang = detect_language(clean_res.redacted_text)
        norm = normalize_bilingual_text(clean_res.redacted_text)
        citizen_hash = hash_citizen_identifier(payload.get("citizen_phone_optional") or "anonymous-demo", PII_HASH_SALT)

        pred = art.classifier.predict_one(norm, repeat_count=int(payload.get("repeat_count", 1)))
        vec = art.embedder.transform([norm], [clean_res.redacted_text])[0]

        # Find top 3 semantic+geo neighbors in same department
        sims = art.embeddings @ vec
        df = art.df
        cand_mask = (df["department_code"] == pred.predicted_department).to_numpy()
        cand_indices = np.where(cand_mask)[0]
        neighbors: List[Dict[str, Any]] = []
        for idx in cand_indices:
            sim = float(sims[idx])
            if sim < 0.45:
                continue
            dist_km = haversine_km(
                float(payload["latitude"]),
                float(payload["longitude"]),
                float(df.iloc[idx]["latitude"]),
                float(df.iloc[idx]["longitude"]),
            )
            if dist_km <= 45.0:
                neighbors.append({
                    "grievance_id": str(df.iloc[idx]["grievance_id"]),
                    "district_name": str(df.iloc[idx]["district_name"]),
                    "block_name": str(df.iloc[idx]["block_name"]),
                    "semantic_similarity": round(sim, 3),
                    "geo_distance_km": round(dist_km, 1),
                    "snippet": str(df.iloc[idx]["raw_text_redacted"])[:150],
                })
        neighbors.sort(key=lambda n: n["semantic_similarity"], reverse=True)

        matching_cluster = next(
            (c for c in art.clusters if c["department_code"] == pred.predicted_department and c["primary_district"] == payload["district_name"]),
            next((c for c in art.clusters if c["department_code"] == pred.predicted_department), None),
        )
        matching_rec = next(
            (r for r in art.recommendations if r["department_code"] == pred.predicted_department and r["district_name"] == payload["district_name"]),
            next((r for r in art.recommendations if r["department_code"] == pred.predicted_department), None),
        )

        return {
            "is_synthetic_demo": True,
            "redacted_text": clean_res.redacted_text,
            "pii_redaction_count": clean_res.redaction_count,
            "pii_types_masked": clean_res.redaction_types,
            "citizen_token_hash": citizen_hash,
            "language_detected": lang,
            "normalized_text": norm,
            "predicted_department": pred.predicted_department,
            "confidence": pred.confidence,
            "urgency_level": pred.urgency_level,
            "top_contributing_terms": pred.top_contributing_terms,
            "classification_explanation": pred.explanation,
            "nearest_duplicates": neighbors[:3],
            "matching_cluster": matching_cluster,
            "advisory_recommendation": matching_rec,
            "governance_notice": (
                "Advisory triage only. Raw PII was masked before analysis. "
                "No automated complaint closure or punitive action is permitted."
            ),
        }


store = AnalyticsStore()
