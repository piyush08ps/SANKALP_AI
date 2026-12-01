"""
Madhya Pradesh CM Helpline 181 - AI Grievance Analytics & Preventive Governance API.
FastAPI entrypoint exposing RBAC-protected analytics, live bilingual NLP triage,
root-cause clusters, Leaflet geospatial hotspots, predictive surge alerts,
explainable recommendations, officer feedback, intervention impact tracking, and audit logs.
"""

from __future__ import annotations

import sys
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

# Ensure backend root is importable when launching via `uvicorn app.main:app`
BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import CORS_ORIGINS
from app.db import (
    InterventionRecord,
    OfficerFeedbackRecord,
    RecommendationStateRecord,
    SessionLocal,
    UserRecord,
    get_db,
    init_db,
)
from app.schemas import (
    AnalyzeGrievanceRequest,
    AnalyzeGrievanceResponse,
    InterventionCreateRequest,
    LoginRequest,
    OfficerFeedbackRequest,
    TokenResponse,
    UserProfile,
)
from app.security import (
    AuthUser,
    create_access_token,
    get_current_user,
    require_roles,
    seed_demo_users,
    verify_password,
)
from app.services.analytics_store import store
from app.services.audit_service import list_audit_events, log_audit_event


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_demo_users(db)
        store.ensure_loaded(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="SANKALP AI — MP CM Helpline 181 Preventive Grievance Analytics API",
    description=(
        "Software-only AI-powered root-cause intelligence and preventive governance platform "
        "using synthetic/de-identified data. Strictly advisory; human oversight required."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS or ["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_origin_regex=r"^(https://.*\.onrender\.com|http://(localhost|127\.0\.0\.1)(:\d+)?)$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/v1/health")
def health_check():
    art = store.ensure_loaded()
    return {
        "status": "ok",
        "dataset_mode": "SYNTHETIC_DEIDENTIFIED_DEMO",
        "records_loaded": int(len(art.df)),
        "embedding_backend": art.classifier_metrics.get("embedding_backend"),
        "governance_guardrail": "NO_AUTOMATED_ADVERSE_ACTION",
    }


@app.post("/api/v1/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    username = payload.username.strip()
    user_row = db.query(UserRecord).filter(UserRecord.username == username).first()
    if not user_row or not user_row.is_active or not verify_password(payload.password, user_row.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    auth_user = AuthUser(
        user_id=user_row.user_id,
        username=user_row.username,
        full_name=user_row.full_name,
        role=user_row.role,
        department_code=user_row.department_code,
        district_name=user_row.district_name,
    )
    token = create_access_token(auth_user)
    log_audit_event(
        db,
        actor_username=auth_user.username,
        actor_role=auth_user.role,
        action_type="LOGIN",
        resource_type="AUTH_SESSION",
        resource_id=auth_user.user_id,
        details={"department_scope": auth_user.department_code, "district_scope": auth_user.district_name},
    )
    return TokenResponse(
        access_token=token,
        user=UserProfile(
            user_id=auth_user.user_id,
            username=auth_user.username,
            full_name=auth_user.full_name,
            role=auth_user.role,
            department_code=auth_user.department_code,
            district_name=auth_user.district_name,
        ),
    )


@app.get("/api/v1/auth/me", response_model=UserProfile)
def get_me(user: AuthUser = Depends(get_current_user)):
    return UserProfile(
        user_id=user.user_id,
        username=user.username,
        full_name=user.full_name,
        role=user.role,
        department_code=user.department_code,
        district_name=user.district_name,
    )


@app.get("/api/v1/dashboard/overview")
def dashboard_overview(
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return store.get_dashboard_overview(user, db)


@app.get("/api/v1/grievances")
def list_grievances(
    department: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    repeat_only: bool = Query(default=False),
    urgency: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    language: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    user: AuthUser = Depends(get_current_user),
):
    items = store.get_grievances(
        user,
        department=department,
        district=district,
        repeat_only=repeat_only,
        urgency=urgency,
        status_filter=status_filter,
        language=language,
        search=search,
        limit=limit,
    )
    return {"count": len(items), "is_synthetic": True, "items": items}


@app.post("/api/v1/grievances/analyze", response_model=AnalyzeGrievanceResponse)
def analyze_grievance(
    payload: AnalyzeGrievanceRequest,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = store.analyze_single_grievance(payload.model_dump())
    log_audit_event(
        db,
        actor_username=user.username,
        actor_role=user.role,
        action_type="LIVE_NLP_ANALYZE",
        resource_type="GRIEVANCE_TRIAGE",
        details={
            "district": payload.district_name,
            "predicted_dept": result["predicted_department"],
            "pii_tokens_masked": result["pii_redaction_count"],
        },
    )
    return result


@app.get("/api/v1/duplicates")
def list_duplicates(user: AuthUser = Depends(get_current_user)):
    art = store.ensure_loaded()
    links = [l for l in art.duplicate_links if store._matches_user_scope(l, user)]
    return {"count": len(links), "items": links}


@app.get("/api/v1/clusters")
def list_root_cause_clusters(user: AuthUser = Depends(get_current_user)):
    art = store.ensure_loaded()
    clusters = [c for c in art.clusters if store._matches_user_scope(c, user)]
    return {"count": len(clusters), "items": clusters}


@app.get("/api/v1/hotspots")
def list_hotspots(user: AuthUser = Depends(get_current_user)):
    art = store.ensure_loaded()
    hotspots = [h for h in art.hotspots if store._matches_user_scope(h, user)]
    return {"count": len(hotspots), "items": hotspots}


@app.get("/api/v1/alerts")
def list_predictive_alerts(user: AuthUser = Depends(get_current_user)):
    art = store.ensure_loaded()
    alerts = [a for a in art.alerts if store._matches_user_scope(a, user)]
    return {"count": len(alerts), "items": alerts}


@app.get("/api/v1/recommendations")
def list_recommendations(
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    recs = store.get_recommendations(user, db)
    return {"count": len(recs), "advisory_only": True, "items": recs}


@app.post("/api/v1/feedback")
def submit_officer_feedback(
    payload: OfficerFeedbackRequest,
    user: AuthUser = Depends(require_roles(["STATE_ANALYST", "DEPT_OFFICER", "DISTRICT_COLLECTOR"])),
    db: Session = Depends(get_db),
):
    art = store.ensure_loaded(db)
    rec = next((r for r in art.recommendations if r["recommendation_id"] == payload.recommendation_id), None)
    if not rec:
        raise HTTPException(status_code=404, detail="Recommendation not found.")
    if not store._matches_user_scope(rec, user):
        raise HTTPException(status_code=403, detail="Recommendation is outside your RBAC scope.")

    status_map = {
        "ACCEPT": "ACCEPTED",
        "MODIFY": "MODIFIED",
        "REJECT": "REJECTED",
        "DEFER": "PENDING_REVIEW",
    }
    new_status = status_map[payload.decision]

    fb = OfficerFeedbackRecord(
        feedback_id=str(uuid.uuid4()),
        recommendation_id=payload.recommendation_id,
        officer_username=user.username,
        officer_role=user.role,
        decision=payload.decision,
        usefulness_rating=payload.usefulness_rating,
        root_cause_accurate=payload.root_cause_accurate,
        officer_notes=payload.officer_notes,
        modified_action=payload.modified_action,
    )
    db.add(fb)

    state_row = db.query(RecommendationStateRecord).filter(
        RecommendationStateRecord.recommendation_id == payload.recommendation_id
    ).first()
    if state_row:
        state_row.status = new_status
        state_row.updated_by = user.username
        state_row.updated_at = datetime.now(timezone.utc)
    else:
        db.add(
            RecommendationStateRecord(
                recommendation_id=payload.recommendation_id,
                status=new_status,
                updated_by=user.username,
            )
        )

    created_intervention_id = None
    if payload.create_intervention and payload.decision in ("ACCEPT", "MODIFY"):
        created_intervention_id = f"INT-2026-{uuid.uuid4().hex[:5].upper()}"
        action_text = payload.modified_action or rec["recommended_action"]
        start_dt = payload.intervention_start_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        db.add(
            InterventionRecord(
                intervention_id=created_intervention_id,
                recommendation_id=payload.recommendation_id,
                district_name=rec["district_name"],
                block_name=rec.get("block_name"),
                department_code=rec["department_code"],
                title=rec["title"],
                action_taken=action_text,
                start_date=start_dt,
                baseline_weekly_vol=float(rec["evidence_summary"].get("cluster_volume", 8)) / 4.0,
                baseline_repeat_pct=float(rec["evidence_summary"].get("repeat_rate_pct", 40.0)),
                verified_by_username=user.username,
            )
        )
        if state_row:
            state_row.status = "IN_EXECUTION"

    db.commit()

    log_audit_event(
        db,
        actor_username=user.username,
        actor_role=user.role,
        action_type="OFFICER_FEEDBACK_SUBMITTED",
        resource_type="RECOMMENDATION",
        resource_id=payload.recommendation_id,
        details={
            "decision": payload.decision,
            "rating": payload.usefulness_rating,
            "root_cause_accurate": payload.root_cause_accurate,
            "created_intervention_id": created_intervention_id,
        },
    )

    return {
        "status": "recorded",
        "recommendation_id": payload.recommendation_id,
        "new_status": new_status,
        "created_intervention_id": created_intervention_id,
    }


@app.get("/api/v1/interventions")
def list_interventions(
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = store.get_interventions(user, db)
    return {"count": len(items), "items": items}


@app.post("/api/v1/interventions")
def create_intervention(
    payload: InterventionCreateRequest,
    user: AuthUser = Depends(require_roles(["STATE_ANALYST", "DEPT_OFFICER", "DISTRICT_COLLECTOR"])),
    db: Session = Depends(get_db),
):
    if user.role == "DEPT_OFFICER" and user.department_code != payload.department_code:
        raise HTTPException(status_code=403, detail="Cannot log intervention for another department.")
    if user.role == "DISTRICT_COLLECTOR" and user.district_name != payload.district_name:
        raise HTTPException(status_code=403, detail="Cannot log intervention for another district.")

    iid = f"INT-2026-{uuid.uuid4().hex[:5].upper()}"
    rec = InterventionRecord(
        intervention_id=iid,
        recommendation_id=payload.recommendation_id,
        district_name=payload.district_name,
        block_name=payload.block_name,
        department_code=payload.department_code,
        title=payload.title,
        action_taken=payload.action_taken,
        start_date=payload.start_date,
        verified_by_username=user.username,
    )
    db.add(rec)
    db.commit()

    log_audit_event(
        db,
        actor_username=user.username,
        actor_role=user.role,
        action_type="INTERVENTION_LOGGED",
        resource_type="INTERVENTION",
        resource_id=iid,
        details={"district": payload.district_name, "department": payload.department_code},
    )
    return {"status": "created", "intervention_id": iid}


@app.get("/api/v1/audit-logs")
def get_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    user: AuthUser = Depends(require_roles(["STATE_ANALYST", "AUDITOR"])),
    db: Session = Depends(get_db),
):
    events = list_audit_events(db, limit=limit)
    return {"count": len(events), "items": events}


@app.post("/api/v1/pipeline/rerun")
def rerun_pipeline(
    user: AuthUser = Depends(require_roles(["STATE_ANALYST"])),
    db: Session = Depends(get_db),
):
    art = store.reload(db=db)
    log_audit_event(
        db,
        actor_username=user.username,
        actor_role=user.role,
        action_type="PIPELINE_RERUN",
        resource_type="ML_PIPELINE",
        details={
            "records": int(len(art.df)),
            "clusters": len(art.clusters),
            "alerts": len(art.alerts),
            "embedding_backend": art.classifier_metrics.get("embedding_backend"),
        },
    )
    return {
        "status": "completed",
        "last_run_at": art.last_run_at,
        "records": int(len(art.df)),
        "clusters": len(art.clusters),
        "alerts": len(art.alerts),
    }
