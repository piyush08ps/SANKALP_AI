"""
Zero-Dependency Live Preview Server (Starlette + Uvicorn + SQLite3 + Real ML Pipeline).
Allows immediate browser launch on environments with Python 3.15 + Starlette/Uvicorn/Sklearn
without requiring Node.js or external FastAPI/SQLAlchemy installation.
Serves the interactive Tailwind CSS + Chart.js + Leaflet.js dashboard at http://127.0.0.1:8000
backed by the real 11-stage ML/NLP pipeline in `app/pipeline/`.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import sqlite3
import sys
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
import uvicorn
from starlette.applications import Starlette
from starlette.responses import HTMLResponse, JSONResponse
from starlette.routing import Route

BACKEND_ROOT = Path(__file__).resolve().parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.pipeline.cleaner import hash_citizen_identifier, scrub_pii
from app.pipeline.duplicate_detector import haversine_km
from app.pipeline.impact_tracker import compute_intervention_impact
from app.pipeline.nlp_engine import detect_language, normalize_bilingual_text
from app.pipeline.orchestrator import PipelineArtifacts, run_full_pipeline
from scripts.generate_synthetic_data import generate_synthetic_dataset

CSV_PATH = BACKEND_ROOT / "data" / "synthetic_mp_181_grievances.csv"
DB_PATH = BACKEND_ROOT / "mp181_preview.db"
SECRET_KEY = os.getenv("APP_SECRET_KEY", "mp181-dev-secret-change-in-production")

ARTIFACTS: Optional[PipelineArtifacts] = None


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def hash_password(password: str) -> str:
    salt = os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return f"pbkdf2_sha256${salt}${dk}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, salt, expected = stored.split("$", 2)
        if algo != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def _b64e(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")


def _b64d(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def create_token(user: Dict[str, Any]) -> str:
    hdr = _b64e(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    now = int(time.time())
    pl = _b64e(
        json.dumps({
            "sub": user["username"],
            "uid": user["user_id"],
            "name": user["full_name"],
            "role": user["role"],
            "dept": user.get("department_code"),
            "dist": user.get("district_name"),
            "iat": now,
            "exp": now + 8 * 3600,
        }).encode("utf-8")
    )
    sig = hmac.new(SECRET_KEY.encode("utf-8"), f"{hdr}.{pl}".encode("ascii"), hashlib.sha256).digest()
    return f"{hdr}.{pl}.{_b64e(sig)}"


def decode_token(auth_header: Optional[str]) -> Optional[Dict[str, Any]]:
    if not auth_header or not auth_header.startswith("Bearer "):
        return None
    token = auth_header.split(" ", 1)[1].strip()
    try:
        hdr, pl, sig = token.split(".", 2)
        expected = hmac.new(SECRET_KEY.encode("utf-8"), f"{hdr}.{pl}".encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _b64d(sig)):
            return None
        payload = json.loads(_b64d(pl).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def init_sqlite_and_pipeline() -> None:
    global ARTIFACTS
    if not CSV_PATH.exists():
        generate_synthetic_dataset(CSV_PATH)
    ARTIFACTS = run_full_pipeline(CSV_PATH)

    conn = get_conn()
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY,
            username TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL,
            department_code TEXT,
            district_name TEXT
        );
        CREATE TABLE IF NOT EXISTS recommendation_states (
            recommendation_id TEXT PRIMARY KEY,
            status TEXT NOT NULL,
            updated_by TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS officer_feedback (
            feedback_id TEXT PRIMARY KEY,
            recommendation_id TEXT NOT NULL,
            officer_username TEXT NOT NULL,
            officer_role TEXT NOT NULL,
            decision TEXT NOT NULL,
            usefulness_rating INTEGER NOT NULL,
            root_cause_accurate INTEGER NOT NULL,
            officer_notes TEXT NOT NULL,
            modified_action TEXT,
            submitted_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS interventions (
            intervention_id TEXT PRIMARY KEY,
            recommendation_id TEXT,
            district_name TEXT NOT NULL,
            block_name TEXT,
            department_code TEXT NOT NULL,
            title TEXT NOT NULL,
            action_taken TEXT NOT NULL,
            start_date TEXT NOT NULL,
            evaluation_date TEXT,
            baseline_weekly_vol REAL DEFAULT 0.0,
            baseline_repeat_pct REAL DEFAULT 0.0,
            verified_by_username TEXT
        );
        CREATE TABLE IF NOT EXISTS audit_logs (
            audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
            actor_username TEXT NOT NULL,
            actor_role TEXT NOT NULL,
            action_type TEXT NOT NULL,
            resource_type TEXT NOT NULL,
            resource_id TEXT,
            details_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """
    )

    demos = [
        ("state_analyst", "Dr. Ananya Sharma (CM 181 State Nodal)", "MP181@StateDemo", "STATE_ANALYST", None, None),
        ("energy_officer", "Rajesh Verma (Nodal Officer - Energy)", "MP181@EnergyDemo", "DEPT_OFFICER", "ENERGY", None),
        ("phe_officer", "Meera Patel (Nodal Officer - PHE Water)", "MP181@PheDemo", "DEPT_OFFICER", "PHE", None),
        ("morena_collector", "District Collectorate Morena", "MP181@MorenaDemo", "DISTRICT_COLLECTOR", None, "Morena"),
        ("audit_officer", "Comptroller & Governance Auditor", "MP181@AuditDemo", "AUDITOR", None, None),
    ]
    for uname, fname, pwd, role, dept, dist in demos:
        cur.execute("SELECT 1 FROM users WHERE username=?", (uname,))
        if not cur.fetchone():
            cur.execute(
                "INSERT INTO users VALUES (?, ?, ?, ?, ?, ?, ?)",
                (str(uuid.uuid4()), uname, fname, hash_password(pwd), role, dept, dist),
            )

    cur.execute("SELECT COUNT(*) FROM interventions")
    if cur.fetchone()[0] == 0:
        for item in ARTIFACTS.interventions:
            cur.execute(
                "INSERT INTO interventions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    item["intervention_id"],
                    item.get("recommendation_id"),
                    item["district_name"],
                    item.get("block_name"),
                    item["department_code"],
                    item["title"],
                    item["action_taken"],
                    item["start_date"],
                    item.get("evaluation_date"),
                    float(item["baseline_weekly_vol"]),
                    float(item["baseline_repeat_pct"]),
                    "system_seed",
                ),
            )
    conn.commit()
    conn.close()


def audit_log(username: str, role: str, action: str, rtype: str, rid: Optional[str], details: Dict[str, Any]) -> None:
    conn = get_conn()
    conn.execute(
        "INSERT INTO audit_logs (actor_username, actor_role, action_type, resource_type, resource_id, details_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (username, role, action, rtype, rid, json.dumps(details, ensure_ascii=False), datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()
    conn.close()


def matches_scope(item: Dict[str, Any], user: Dict[str, Any]) -> bool:
    role = user.get("role")
    if role == "DEPT_OFFICER" and user.get("dept"):
        return item.get("department_code") == user["dept"]
    if role == "DISTRICT_COLLECTOR" and user.get("dist"):
        return item.get("district_name") == user["dist"] or item.get("primary_district") == user["dist"]
    return True


def scope_df(df: pd.DataFrame, user: Dict[str, Any]) -> pd.DataFrame:
    out = df
    if user.get("role") == "DEPT_OFFICER" and user.get("dept"):
        out = out[out["department_code"] == user["dept"]]
    elif user.get("role") == "DISTRICT_COLLECTOR" and user.get("dist"):
        out = out[out["district_name"] == user["dist"]]
    return out


def require_user(request) -> Optional[Dict[str, Any]]:
    return decode_token(request.headers.get("authorization"))


async def api_login(request):
    body = await request.json()
    conn = get_conn()
    row = conn.execute("SELECT * FROM users WHERE username=?", (body.get("username", ""),)).fetchone()
    conn.close()
    if not row or not verify_password(body.get("password", ""), row["password_hash"]):
        return JSONResponse({"detail": "Invalid username or password."}, status_code=401)
    user = dict(row)
    token = create_token(user)
    audit_log(user["username"], user["role"], "LOGIN", "AUTH_SESSION", user["user_id"], {"dept": user["department_code"], "dist": user["district_name"]})
    return JSONResponse({
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "user_id": user["user_id"],
            "username": user["username"],
            "full_name": user["full_name"],
            "role": user["role"],
            "department_code": user["department_code"],
            "district_name": user["district_name"],
        },
    })


def build_recommendations(user: Dict[str, Any]) -> List[Dict[str, Any]]:
    assert ARTIFACTS is not None
    conn = get_conn()
    states = {r["recommendation_id"]: r["status"] for r in conn.execute("SELECT * FROM recommendation_states").fetchall()}
    fbs = [dict(r) for r in conn.execute("SELECT * FROM officer_feedback ORDER BY submitted_at DESC").fetchall()]
    conn.close()

    fb_map: Dict[str, List[Dict[str, Any]]] = {}
    for fb in fbs:
        fb["root_cause_accurate"] = bool(fb["root_cause_accurate"])
        fb_map.setdefault(fb["recommendation_id"], []).append(fb)

    out = []
    for rec in ARTIFACTS.recommendations:
        if not matches_scope(rec, user):
            continue
        item = dict(rec)
        rid = item["recommendation_id"]
        item["status"] = states.get(rid, item["status"])
        item["feedback_history"] = fb_map.get(rid, [])
        out.append(item)
    return out


def build_interventions(user: Dict[str, Any]) -> List[Dict[str, Any]]:
    assert ARTIFACTS is not None
    conn = get_conn()
    rows = [dict(r) for r in conn.execute("SELECT * FROM interventions ORDER BY start_date DESC").fetchall()]
    conn.close()
    out = []
    for r in rows:
        if not matches_scope(r, user):
            continue
        out.append(compute_intervention_impact(ARTIFACTS.df, r))
    return out


async def api_overview(request):
    user = require_user(request)
    if not user:
        return JSONResponse({"detail": "Unauthorized"}, status_code=401)
    assert ARTIFACTS is not None
    df = scope_df(ARTIFACTS.df, user)
    total = int(len(df))
    rep = int(df["is_repeat_grievance"].astype(bool).sum()) if total else 0
    dups = int(df["duplicate_group_id"].notna().sum()) if total else 0
    alerts = [a for a in ARTIFACTS.alerts if matches_scope(a, user)]
    clusters = [c for c in ARTIFACTS.clusters if matches_scope(c, user)]
    hotspots = [h for h in ARTIFACTS.hotspots if matches_scope(h, user)]
    recs = build_recommendations(user)
    intervs = build_interventions(user)

    work = df.copy()
    work["created_dt"] = pd.to_datetime(work["created_at"])
    weekly = []
    if total:
        work["week_start"] = work["created_dt"].dt.to_period("W").apply(lambda p: p.start_time.strftime("%Y-%m-%d"))
        weekly = (
            work.groupby("week_start", as_index=False)
            .agg(total=("grievance_id", "count"), repeats=("is_repeat_grievance", lambda s: int(pd.Series(s).astype(bool).sum())))
            .sort_values("week_start")
            .tail(14)
            .to_dict(orient="records")
        )
    dept_b = (
        df.groupby("department_code", as_index=False)
        .agg(total=("grievance_id", "count"), repeats=("is_repeat_grievance", lambda s: int(pd.Series(s).astype(bool).sum())))
        .sort_values("total", ascending=False)
        .to_dict(orient="records")
        if total else []
    )
    lang_b = df["language_detected"].value_counts().to_dict() if total else {}

    return JSONResponse({
        "kpis": {
            "total_grievances": total,
            "repeat_grievances": rep,
            "repeat_rate_pct": round((rep / total) * 100, 1) if total else 0.0,
            "semantic_duplicates_linked": dups,
            "active_root_cause_clusters": len(clusters),
            "critical_hotspots": sum(1 for h in hotspots if h["hotspot_tier"] == "CRITICAL"),
            "predictive_alerts_active": len(alerts),
            "pending_recommendations": sum(1 for r in recs if r["status"] == "PENDING_REVIEW"),
            "tracked_interventions": len(intervs),
            "pii_tokens_masked": ARTIFACTS.pii_total_tokens_masked,
        },
        "model_metrics": ARTIFACTS.classifier_metrics,
        "weekly_trend": weekly,
        "department_breakdown": dept_b,
        "language_breakdown": lang_b,
    })


async def api_grievances(request):
    user = require_user(request)
    if not user:
        return JSONResponse({"detail": "Unauthorized"}, status_code=401)
    assert ARTIFACTS is not None
    df = scope_df(ARTIFACTS.df, user)
    cols = [
        "grievance_id", "district_name", "block_name", "language_detected",
        "predicted_dept", "dept_confidence", "is_repeat_grievance", "repeat_count", "raw_text_redacted"
    ]
    items = df.sort_values("created_at", ascending=False).head(30)[cols].fillna("").to_dict(orient="records")
    return JSONResponse({"items": items})


async def api_analyze(request):
    user = require_user(request)
    if not user:
        return JSONResponse({"detail": "Unauthorized"}, status_code=401)
    assert ARTIFACTS is not None
    p = await request.json()
    clean_res = scrub_pii(p["raw_text"])
    lang = detect_language(clean_res.redacted_text)
    norm = normalize_bilingual_text(clean_res.redacted_text)
    chash = hash_citizen_identifier(p.get("citizen_phone_optional") or "anonymous-demo")
    pred = ARTIFACTS.classifier.predict_one(norm, repeat_count=int(p.get("repeat_count", 1)))
    vec = ARTIFACTS.embedder.transform([norm], [clean_res.redacted_text])[0]
    sims = ARTIFACTS.embeddings @ vec
    df = ARTIFACTS.df
    neighbors = []
    for idx in np.where((df["department_code"] == pred.predicted_department).to_numpy())[0]:
        sim = float(sims[idx])
        if sim < 0.45:
            continue
        dkm = haversine_km(float(p["latitude"]), float(p["longitude"]), float(df.iloc[idx]["latitude"]), float(df.iloc[idx]["longitude"]))
        if dkm <= 45.0:
            neighbors.append({
                "grievance_id": str(df.iloc[idx]["grievance_id"]),
                "district_name": str(df.iloc[idx]["district_name"]),
                "block_name": str(df.iloc[idx]["block_name"]),
                "semantic_similarity": round(sim, 3),
                "geo_distance_km": round(dkm, 1),
                "snippet": str(df.iloc[idx]["raw_text_redacted"])[:150],
            })
    neighbors.sort(key=lambda x: x["semantic_similarity"], reverse=True)
    rec = next((r for r in ARTIFACTS.recommendations if r["department_code"] == pred.predicted_department and r["district_name"] == p["district_name"]), None)
    audit_log(user["sub"], user["role"], "LIVE_NLP_ANALYZE", "GRIEVANCE_TRIAGE", None, {"district": p["district_name"], "predicted_dept": pred.predicted_department, "pii_masked": clean_res.redaction_count})
    return JSONResponse({
        "redacted_text": clean_res.redacted_text,
        "pii_redaction_count": clean_res.redaction_count,
        "citizen_token_hash": chash,
        "language_detected": lang,
        "predicted_department": pred.predicted_department,
        "confidence": pred.confidence,
        "urgency_level": pred.urgency_level,
        "classification_explanation": pred.explanation,
        "nearest_duplicates": neighbors[:3],
        "advisory_recommendation": rec,
        "governance_notice": "Advisory triage only. Raw PII masked before analysis. No automated adverse action permitted.",
    })


async def api_clusters(request):
    user = require_user(request)
    if not user:
        return JSONResponse({"detail": "Unauthorized"}, status_code=401)
    assert ARTIFACTS is not None
    return JSONResponse({"items": [c for c in ARTIFACTS.clusters if matches_scope(c, user)]})


async def api_duplicates(request):
    user = require_user(request)
    if not user:
        return JSONResponse({"detail": "Unauthorized"}, status_code=401)
    assert ARTIFACTS is not None
    return JSONResponse({"items": [d for d in ARTIFACTS.duplicate_links if matches_scope(d, user)]})


async def api_hotspots(request):
    user = require_user(request)
    if not user:
        return JSONResponse({"detail": "Unauthorized"}, status_code=401)
    assert ARTIFACTS is not None
    return JSONResponse({"items": [h for h in ARTIFACTS.hotspots if matches_scope(h, user)]})


async def api_alerts(request):
    user = require_user(request)
    if not user:
        return JSONResponse({"detail": "Unauthorized"}, status_code=401)
    assert ARTIFACTS is not None
    return JSONResponse({"items": [a for a in ARTIFACTS.alerts if matches_scope(a, user)]})


async def api_recommendations(request):
    user = require_user(request)
    if not user:
        return JSONResponse({"detail": "Unauthorized"}, status_code=401)
    return JSONResponse({"items": build_recommendations(user)})


async def api_feedback(request):
    user = require_user(request)
    if not user:
        return JSONResponse({"detail": "Unauthorized"}, status_code=401)
    if user["role"] not in ("STATE_ANALYST", "DEPT_OFFICER", "DISTRICT_COLLECTOR"):
        return JSONResponse({"detail": "Role not permitted to submit feedback."}, status_code=403)
    assert ARTIFACTS is not None
    p = await request.json()
    rec = next((r for r in ARTIFACTS.recommendations if r["recommendation_id"] == p["recommendation_id"]), None)
    if not rec:
        return JSONResponse({"detail": "Recommendation not found"}, status_code=404)
    smap = {"ACCEPT": "ACCEPTED", "MODIFY": "MODIFIED", "REJECT": "REJECTED", "DEFER": "PENDING_REVIEW"}
    new_status = smap[p["decision"]]
    conn = get_conn()
    conn.execute(
        "INSERT INTO officer_feedback VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            str(uuid.uuid4()),
            p["recommendation_id"],
            user["sub"],
            user["role"],
            p["decision"],
            int(p["usefulness_rating"]),
            1 if p["root_cause_accurate"] else 0,
            p["officer_notes"],
            p.get("modified_action"),
            datetime.now(timezone.utc).isoformat(),
        ),
    )
    if p.get("create_intervention") and p["decision"] in ("ACCEPT", "MODIFY"):
        new_status = "IN_EXECUTION"
        iid = f"INT-2026-{uuid.uuid4().hex[:5].upper()}"
        conn.execute(
            "INSERT INTO interventions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                iid,
                p["recommendation_id"],
                rec["district_name"],
                rec.get("block_name"),
                rec["department_code"],
                rec["title"],
                p.get("modified_action") or rec["recommended_action"],
                datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                None,
                float(rec["evidence_summary"].get("cluster_volume", 8)) / 4.0,
                float(rec["evidence_summary"].get("repeat_rate_pct", 40.0)),
                user["sub"],
            ),
        )
    conn.execute(
        "INSERT OR REPLACE INTO recommendation_states VALUES (?, ?, ?, ?)",
        (p["recommendation_id"], new_status, user["sub"], datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()
    conn.close()
    audit_log(user["sub"], user["role"], "OFFICER_FEEDBACK_SUBMITTED", "RECOMMENDATION", p["recommendation_id"], {"decision": p["decision"], "rating": p["usefulness_rating"]})
    return JSONResponse({"status": "recorded", "new_status": new_status})


async def api_interventions(request):
    user = require_user(request)
    if not user:
        return JSONResponse({"detail": "Unauthorized"}, status_code=401)
    if request.method == "POST":
        if user["role"] not in ("STATE_ANALYST", "DEPT_OFFICER", "DISTRICT_COLLECTOR"):
            return JSONResponse({"detail": "Forbidden"}, status_code=403)
        p = await request.json()
        iid = f"INT-2026-{uuid.uuid4().hex[:5].upper()}"
        conn = get_conn()
        conn.execute(
            "INSERT INTO interventions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (iid, None, p["district_name"], p.get("block_name"), p["department_code"], p["title"], p["action_taken"], p["start_date"], None, 0.0, 0.0, user["sub"]),
        )
        conn.commit()
        conn.close()
        audit_log(user["sub"], user["role"], "INTERVENTION_LOGGED", "INTERVENTION", iid, {"district": p["district_name"], "dept": p["department_code"]})
        return JSONResponse({"status": "created", "intervention_id": iid})
    return JSONResponse({"items": build_interventions(user)})


async def api_audit_logs(request):
    user = require_user(request)
    if not user:
        return JSONResponse({"detail": "Unauthorized"}, status_code=401)
    if user["role"] not in ("STATE_ANALYST", "AUDITOR"):
        return JSONResponse({"detail": "Forbidden"}, status_code=403)
    conn = get_conn()
    rows = [dict(r) for r in conn.execute("SELECT * FROM audit_logs ORDER BY audit_id DESC LIMIT 100").fetchall()]
    conn.close()
    for r in rows:
        r["details"] = json.loads(r["details_json"])
    return JSONResponse({"items": rows})


async def api_rerun(request):
    global ARTIFACTS
    user = require_user(request)
    if not user or user["role"] != "STATE_ANALYST":
        return JSONResponse({"detail": "Forbidden"}, status_code=403)
    ARTIFACTS = run_full_pipeline(CSV_PATH)
    audit_log(user["sub"], user["role"], "PIPELINE_RERUN", "ML_PIPELINE", None, {"records": len(ARTIFACTS.df), "clusters": len(ARTIFACTS.clusters)})
    return JSONResponse({"status": "completed", "records": len(ARTIFACTS.df)})


DASHBOARD_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>SANKALP AI — MP CM Helpline 181 Grievance Intelligence</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.6/dist/chart.umd.min.js"></script>
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
</head>
<body class="bg-slate-50 text-slate-900 min-h-screen flex flex-col">
  <div class="bg-amber-50 border-b border-amber-200 px-4 py-2 text-xs text-amber-950 flex flex-wrap items-center justify-between gap-2">
    <span><strong>SYNTHETIC / DE-IDENTIFIED DEMO DATA:</strong> Simulated MP CM Helpline 181 records for preventive governance prototyping — NOT real government statistics.</span>
    <span class="bg-amber-100 border border-amber-300 rounded px-2 py-0.5 font-semibold text-[11px]">Human-in-the-Loop Advisory Only • No Automated Adverse Action</span>
  </div>

  <div id="login-view" class="flex-1 flex items-center justify-center p-4">
    <div class="bg-white border border-slate-200 rounded-2xl shadow-lg max-w-md w-full p-6 space-y-5">
      <div class="flex items-center gap-3">
        <div class="w-11 h-11 rounded-xl bg-[#0F2942] text-white flex items-center justify-center font-bold text-lg">181</div>
        <div>
          <h1 class="text-lg font-bold">SANKALP AI</h1>
          <p class="text-xs text-slate-500">MP CM Helpline 181 • Preventive Grievance Intelligence</p>
        </div>
      </div>
      <div class="bg-slate-50 border border-slate-200 rounded-lg p-3 text-xs space-y-2">
        <div class="font-semibold text-slate-700">Quick RBAC Role Switch (Demo):</div>
        <div class="flex flex-wrap gap-1.5" id="demo-role-buttons"></div>
      </div>
      <form id="login-form" class="space-y-3 text-xs">
        <div><label class="block font-semibold mb-1">Username</label><input id="login-user" value="state_analyst" class="w-full border rounded-lg p-2.5" required /></div>
        <div><label class="block font-semibold mb-1">Password</label><input id="login-pass" type="password" value="MP181@StateDemo" class="w-full border rounded-lg p-2.5" required /></div>
        <div id="login-error" class="hidden text-red-700 bg-red-50 p-2 rounded"></div>
        <button type="submit" class="w-full py-2.5 rounded-lg bg-[#0F2942] text-white font-semibold hover:bg-slate-800">Sign In with RBAC Session</button>
      </form>
    </div>
  </div>

  <div id="app-view" class="hidden flex-1 flex flex-col">
    <header class="bg-[#0F2942] text-white px-6 py-3 flex flex-wrap items-center justify-between gap-4 shadow">
      <div class="flex items-center gap-3">
        <div class="w-9 h-9 rounded-lg bg-amber-500 text-slate-950 font-extrabold flex items-center justify-center">181</div>
        <div>
          <h1 class="text-base font-bold">SANKALP AI — Madhya Pradesh CM Helpline 181 Command Center</h1>
          <p class="text-[11px] text-slate-300">Root-Cause Intelligence • Bilingual Hindi/English NLP • Geospatial Hotspots • Human-in-the-Loop</p>
        </div>
      </div>
      <div class="flex items-center gap-3 text-xs">
        <div class="bg-slate-800 border border-slate-700 rounded-lg px-3 py-1.5">
          <div id="user-name" class="font-semibold"></div>
          <div id="user-scope" class="text-[10px] text-slate-300"></div>
        </div>
        <button id="btn-rerun" class="hidden bg-slate-700 hover:bg-slate-600 px-3 py-2 rounded-lg font-medium">Re-run ML</button>
        <button id="btn-logout" class="bg-red-600 hover:bg-red-700 px-3 py-2 rounded-lg font-medium">Sign Out</button>
      </div>
    </header>

    <nav id="nav-tabs" class="bg-white border-b border-slate-200 px-6 flex gap-1 overflow-x-auto text-xs font-semibold"></nav>
    <main id="main-content" class="flex-1 max-w-7xl w-full mx-auto p-6 space-y-6"></main>
  </div>

<script>
const DEMOS = [
  { label: "State Nodal Analyst", u: "state_analyst", p: "MP181@StateDemo" },
  { label: "Energy Dept Officer", u: "energy_officer", p: "MP181@EnergyDemo" },
  { label: "PHE Water Officer", u: "phe_officer", p: "MP181@PheDemo" },
  { label: "Collector (Morena)", u: "morena_collector", p: "MP181@MorenaDemo" },
  { label: "Governance Auditor", u: "audit_officer", p: "MP181@AuditDemo" },
];
let STATE = { token: localStorage.getItem("mp181_t") || "", user: JSON.parse(localStorage.getItem("mp181_u") || "null"), tab: "overview", data: {}, charts: [], map: null };

const btnBox = document.getElementById("demo-role-buttons");
DEMOS.forEach(d => {
  const b = document.createElement("button");
  b.type = "button";
  b.className = "px-2 py-1 rounded border bg-white text-slate-700 border-slate-300 hover:bg-slate-100 text-[11px]";
  b.textContent = d.label;
  b.onclick = () => { document.getElementById("login-user").value = d.u; document.getElementById("login-pass").value = d.p; };
  btnBox.appendChild(b);
});

async function api(path, opts = {}) {
  const res = await fetch("/api/v1" + path, {
    ...opts,
    headers: { "Content-Type": "application/json", ...(STATE.token ? { Authorization: "Bearer " + STATE.token } : {}), ...(opts.headers || {}) }
  });
  const j = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(j.detail || "API Error " + res.status);
  return j;
}

document.getElementById("login-form").onsubmit = async (e) => {
  e.preventDefault();
  const errEl = document.getElementById("login-error");
  errEl.classList.add("hidden");
  try {
    const res = await api("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username: document.getElementById("login-user").value, password: document.getElementById("login-pass").value })
    });
    STATE.token = res.access_token; STATE.user = res.user;
    localStorage.setItem("mp181_t", STATE.token); localStorage.setItem("mp181_u", JSON.stringify(STATE.user));
    await bootApp();
  } catch (err) {
    errEl.textContent = err.message; errEl.classList.remove("hidden");
  }
};

document.getElementById("btn-logout").onclick = () => {
  localStorage.removeItem("mp181_t"); localStorage.removeItem("mp181_u");
  STATE.token = ""; STATE.user = null;
  document.getElementById("app-view").classList.add("hidden");
  document.getElementById("login-view").classList.remove("hidden");
};

document.getElementById("btn-rerun").onclick = async () => {
  await api("/pipeline/rerun", { method: "POST" });
  await loadAll();
  renderTab();
};

async function loadAll() {
  const [ov, cl, du, hs, al, rc, iv, gr] = await Promise.all([
    api("/dashboard/overview"), api("/clusters"), api("/duplicates"), api("/hotspots"),
    api("/alerts"), api("/recommendations"), api("/interventions"), api("/grievances")
  ]);
  STATE.data = { ov, cl: cl.items, du: du.items, hs: hs.items, al: al.items, rc: rc.items, iv: iv.items, gr: gr.items, logs: [] };
  if (["STATE_ANALYST", "AUDITOR"].includes(STATE.user.role)) {
    const lg = await api("/audit-logs");
    STATE.data.logs = lg.items;
  }
}

async function bootApp() {
  document.getElementById("login-view").classList.add("hidden");
  document.getElementById("app-view").classList.remove("hidden");
  document.getElementById("user-name").textContent = STATE.user.full_name;
  document.getElementById("user-scope").textContent = `Role: ${STATE.user.role}${STATE.user.department_code ? " • Dept: " + STATE.user.department_code : ""}${STATE.user.district_name ? " • Dist: " + STATE.user.district_name : ""}`;
  document.getElementById("btn-rerun").classList.toggle("hidden", STATE.user.role !== "STATE_ANALYST");
  await loadAll();
  renderNav();
  renderTab();
}

function renderNav() {
  const tabs = [
    ["overview", "Executive Overview"], ["map", "Geospatial Hotspots"], ["clusters", "Root Causes & Duplicates"],
    ["alerts", "Alerts & Recommendations"], ["impact", "Intervention Impact"], ["analyzer", "Live Bilingual NLP Triage"],
    ...(["STATE_ANALYST", "AUDITOR"].includes(STATE.user.role) ? [["audit", "Governance Audit Logs"]] : [])
  ];
  const nav = document.getElementById("nav-tabs");
  nav.innerHTML = "";
  tabs.forEach(([id, label]) => {
    const b = document.createElement("button");
    b.textContent = label;
    b.className = `px-4 py-3 border-b-2 whitespace-nowrap ${STATE.tab === id ? "border-[#0F2942] text-[#0F2942]" : "border-transparent text-slate-500 hover:text-slate-800"}`;
    b.onclick = () => { STATE.tab = id; renderNav(); renderTab(); };
    nav.appendChild(b);
  });
}

function clearCharts() { STATE.charts.forEach(c => c.destroy()); STATE.charts = []; if (STATE.map) { STATE.map.remove(); STATE.map = null; } }

function renderTab() {
  clearCharts();
  const root = document.getElementById("main-content");
  const d = STATE.data;
  if (STATE.tab === "overview") {
    const k = d.ov.kpis;
    root.innerHTML = `
      <div class="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
        ${kpi("Total Grievances (Syn)", k.total_grievances, "text-[#0F2942]")}
        ${kpi("Repeat Rate", k.repeat_rate_pct + "%", "text-red-700")}
        ${kpi("Duplicates Linked", k.semantic_duplicates_linked, "text-amber-700")}
        ${kpi("Root-Cause Clusters", k.active_root_cause_clusters, "text-[#0F2942]")}
        ${kpi("Critical Hotspots", k.critical_hotspots, "text-red-700")}
        ${kpi("PII Tokens Masked", k.pii_tokens_masked, "text-emerald-700")}
      </div>
      <div class="bg-white border rounded-xl px-4 py-2.5 text-xs flex flex-wrap justify-between text-slate-600">
        <span><b>Classifier 5-Fold CV Accuracy:</b> ${(d.ov.model_metrics.cv_accuracy*100).toFixed(1)}% • <b>Embedding Engine:</b> ${d.ov.model_metrics.embedding_backend}</span>
        <span><b>Pending Preventive Reviews:</b> ${k.pending_recommendations} • <b>Active Surge Alerts:</b> ${k.predictive_alerts_active}</span>
      </div>
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div class="lg:col-span-6 bg-white border rounded-xl p-4"><h3 class="text-sm font-semibold mb-2">Weekly Volume vs Repeat Trajectory</h3><div class="h-64"><canvas id="c-trend"></canvas></div></div>
        <div class="lg:col-span-4 bg-white border rounded-xl p-4"><h3 class="text-sm font-semibold mb-2">Department Repeat Burden</h3><div class="h-64"><canvas id="c-dept"></canvas></div></div>
        <div class="lg:col-span-2 bg-white border rounded-xl p-4"><h3 class="text-sm font-semibold mb-2">NLP Language Mix</h3><div class="h-64"><canvas id="c-lang"></canvas></div></div>
      </div>
      <div class="bg-white border rounded-xl p-4 overflow-x-auto">
        <h3 class="text-sm font-semibold mb-3">Recent De-Identified & PII-Scrubbed Grievances</h3>
        <table class="w-full text-xs text-left"><thead class="bg-slate-100 uppercase"><tr><th class="p-2">ID</th><th class="p-2">District / Block</th><th class="p-2">Lang</th><th class="p-2">Predicted Dept</th><th class="p-2">Repeat</th><th class="p-2">Redacted Text</th></tr></thead>
        <tbody class="divide-y">${d.gr.slice(0,12).map(g => `<tr><td class="p-2 font-mono">${g.grievance_id}</td><td class="p-2">${g.district_name} / ${g.block_name}</td><td class="p-2 uppercase font-bold">${g.language_detected}</td><td class="p-2">${g.predicted_dept} (${(g.dept_confidence*100).toFixed(0)}%)</td><td class="p-2">${g.is_repeat_grievance ? "Yes ("+g.repeat_count+"x)" : "No"}</td><td class="p-2 text-slate-600 max-w-md truncate">${esc(g.raw_text_redacted)}</td></tr>`).join("")}</tbody></table>
      </div>`;
    STATE.charts.push(new Chart(document.getElementById("c-trend"), {
      type: "line",
      data: { labels: d.ov.weekly_trend.map(w => w.week_start), datasets: [
        { label: "Total", data: d.ov.weekly_trend.map(w => w.total), borderColor: "#0F2942", tension: 0.3 },
        { label: "Repeats", data: d.ov.weekly_trend.map(w => w.repeats), borderColor: "#DC2626", tension: 0.3 }
      ]}, options: { responsive: true, maintainAspectRatio: false }
    }));
    STATE.charts.push(new Chart(document.getElementById("c-dept"), {
      type: "bar",
      data: { labels: d.ov.department_breakdown.map(x => x.department_code), datasets: [
        { label: "Non-Repeat", data: d.ov.department_breakdown.map(x => x.total - x.repeats), backgroundColor: "#1E40AF" },
        { label: "Repeats", data: d.ov.department_breakdown.map(x => x.repeats), backgroundColor: "#F59E0B" }
      ]}, options: { responsive: true, maintainAspectRatio: false, scales: { x: { stacked: true }, y: { stacked: true } } }
    }));
    const lk = Object.keys(d.ov.language_breakdown);
    STATE.charts.push(new Chart(document.getElementById("c-lang"), {
      type: "doughnut",
      data: { labels: lk, datasets: [{ data: lk.map(x => d.ov.language_breakdown[x]), backgroundColor: ["#0F2942", "#D97706", "#047857"] }] },
      options: { responsive: true, maintainAspectRatio: false }
    }));
  } else if (STATE.tab === "map") {
    const colors = { CRITICAL: "#DC2626", HIGH: "#D97706", MODERATE: "#0284C7", LOW: "#059669" };
    root.innerHTML = `
      <div class="bg-white border rounded-xl p-4 space-y-3">
        <h3 class="text-base font-semibold">Madhya Pradesh Geospatial Hotspot Map (Getis-Ord Gi* Spatial Concentration)</h3>
        <div id="mp-map" class="w-full h-[430px] rounded-lg border"></div>
      </div>
      <div class="bg-white border rounded-xl p-4 overflow-x-auto">
        <table class="w-full text-xs text-left"><thead class="bg-slate-100 uppercase"><tr><th class="p-2">District / Block</th><th class="p-2">Dept</th><th class="p-2">Tier</th><th class="p-2">Volume</th><th class="p-2">Repeat %</th><th class="p-2">Gi* Z</th><th class="p-2">Top Root Cause</th></tr></thead>
        <tbody class="divide-y">${d.hs.slice(0,15).map(h => `<tr><td class="p-2 font-medium">${h.district_name} / ${h.block_name}</td><td class="p-2">${h.department_code}</td><td class="p-2"><span class="px-2 py-0.5 rounded-full text-white text-[11px] font-bold" style="background:${colors[h.hotspot_tier]}">${h.hotspot_tier}</span></td><td class="p-2 font-bold">${h.total_grievances}</td><td class="p-2">${(h.repeat_rate*100).toFixed(1)}%</td><td class="p-2 font-mono">${h.gi_star_zscore}</td><td class="p-2 text-slate-600">${esc(h.top_root_cause)}</td></tr>`).join("")}</tbody></table>
      </div>`;
    const map = L.map("mp-map").setView([23.4733, 77.9470], 6);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { attribution: "&copy; OpenStreetMap" }).addTo(map);
    d.hs.forEach(h => {
      const c = colors[h.hotspot_tier] || "#0284C7";
      L.circleMarker([h.latitude, h.longitude], { radius: Math.min(20, Math.max(7, 5 + h.total_grievances*0.5)), color: c, fillColor: c, fillOpacity: 0.55 })
        .bindPopup(`<b>${h.district_name} — ${h.block_name}</b><br/>Dept: ${h.department_code} | Tier: <b>${h.hotspot_tier}</b><br/>Total: ${h.total_grievances} | Repeat: ${(h.repeat_rate*100).toFixed(1)}%<br/>Gi* Z: ${h.gi_star_zscore}<br/>${esc(h.top_root_cause)}`)
        .addTo(map);
    });
    STATE.map = map;
  } else if (STATE.tab === "clusters") {
    root.innerHTML = `
      <div class="bg-white border rounded-xl p-5 space-y-4">
        <h3 class="text-base font-semibold">Root-Cause Clusters (Bilingual c-TF-IDF)</h3>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">${d.cl.map(c => `
          <div class="border rounded-lg p-4 bg-slate-50/50 space-y-2">
            <div class="flex justify-between"><span class="text-[11px] font-bold bg-blue-100 text-blue-900 px-2 py-0.5 rounded">Cluster #${c.cluster_id} • ${c.department_code}</span><span class="text-xs font-bold bg-red-50 text-red-700 px-2 py-0.5 rounded border border-red-200">Severity ${c.severity_score}</span></div>
            <h4 class="text-sm font-semibold">${esc(c.cluster_label)}</h4>
            <p class="text-xs text-slate-600">${esc(c.root_cause_summary)}</p>
            <div class="flex flex-wrap gap-1">${c.top_keywords.map(k => `<span class="text-[11px] bg-white border px-2 py-0.5 rounded">${esc(k)}</span>`).join("")}</div>
          </div>`).join("")}
        </div>
      </div>
      <div class="bg-white border rounded-xl p-5 overflow-x-auto">
        <h3 class="text-base font-semibold mb-3">Semantic & Spatio-Temporal Duplicate Links (${d.du.length})</h3>
        <table class="w-full text-xs text-left"><thead class="bg-slate-100 uppercase"><tr><th class="p-2">Group</th><th class="p-2">Source</th><th class="p-2">Target</th><th class="p-2">District / Dept</th><th class="p-2">Sim</th><th class="p-2">Geo / Time</th></tr></thead>
        <tbody class="divide-y">${d.du.slice(0,18).map(x => `<tr><td class="p-2 font-mono font-bold text-blue-800">${x.duplicate_group_id}</td><td class="p-2 font-mono">${x.source_grievance_id}</td><td class="p-2 font-mono">${x.target_grievance_id}</td><td class="p-2">${x.district_name} (${x.department_code})</td><td class="p-2 font-bold text-emerald-700">${(x.semantic_similarity*100).toFixed(1)}%</td><td class="p-2">${x.geo_distance_km} km / ${x.time_delta_hours}h</td></tr>`).join("")}</tbody></table>
      </div>`;
  } else if (STATE.tab === "alerts") {
    const canRev = ["STATE_ANALYST", "DEPT_OFFICER", "DISTRICT_COLLECTOR"].includes(STATE.user.role);
    root.innerHTML = `
      <div class="bg-white border rounded-xl p-5 space-y-4">
        <h3 class="text-base font-semibold">Predictive Surge Alerts (EWMA + Slope + Z-Score)</h3>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">${d.al.map(a => `
          <div class="border rounded-lg p-4 bg-slate-50/50 space-y-2">
            <div class="flex justify-between text-xs font-bold"><span>${a.district_name} • ${a.department_code}</span><span class="px-2 py-0.5 rounded bg-red-100 text-red-800">${a.alert_severity} (Z=${a.z_score})</span></div>
            <p class="text-xs text-slate-600">${esc(a.rationale)}</p>
          </div>`).join("")}
        </div>
      </div>
      <div class="bg-white border rounded-xl p-5 space-y-4">
        <h3 class="text-base font-semibold">Explainable Preventive Recommendations & Human Oversight</h3>
        <div class="space-y-3">${d.rc.map(r => `
          <div class="border rounded-lg p-4 space-y-2">
            <div class="flex flex-wrap justify-between gap-2"><span class="font-mono text-xs font-bold">${r.recommendation_id} • ${r.district_name} (${r.department_code})</span><span class="text-xs bg-emerald-50 text-emerald-800 border border-emerald-200 px-2 py-0.5 rounded">Advisory Only • Status: <b>${r.status}</b></span></div>
            <h4 class="text-sm font-semibold">${esc(r.title)}</h4>
            <p class="text-xs bg-slate-50 border rounded p-2.5"><b>Action:</b> ${esc(r.recommended_action)}</p>
            <p class="text-xs text-slate-600"><b>Evidence:</b> ${esc(r.evidence_summary?.explainability_note || "")}</p>
            ${(r.feedback_history || []).map(f => `<div class="text-[11px] bg-emerald-50 border border-emerald-200 rounded p-2"><b>${f.officer_username}</b> (${f.decision}, ${f.usefulness_rating}/5): ${esc(f.officer_notes)}</div>`).join("")}
            ${canRev ? `<button onclick="openFb('${r.recommendation_id}')" class="text-xs font-semibold px-3 py-1.5 rounded bg-[#0F2942] text-white">Review & Submit Feedback</button>` : ""}
          </div>`).join("")}
        </div>
      </div>`;
  } else if (STATE.tab === "impact") {
    root.innerHTML = `
      <div class="bg-white border rounded-xl p-5 space-y-4">
        <h3 class="text-base font-semibold">Preventive Intervention Impact Measurement (Before vs After)</h3>
        <div class="h-64"><canvas id="c-imp"></canvas></div>
        <div class="space-y-3">${d.iv.map(i => `
          <div class="border rounded-lg p-4">
            <div class="flex justify-between text-xs font-bold mb-1"><span>${i.intervention_id} • ${i.district_name} (${i.department_code}) • ${i.start_date}</span><span class="px-2 py-0.5 rounded bg-slate-100">${i.impact_verdict}</span></div>
            <div class="text-sm font-semibold">${esc(i.title)}</div>
            <p class="text-xs text-slate-600 my-1">${esc(i.action_taken)}</p>
            <div class="text-xs bg-slate-50 border rounded p-2">Weekly Volume: <b>${i.baseline_weekly_vol} → ${i.post_weekly_vol}</b> (${i.volume_change_pct}%) | Repeat %: <b>${i.baseline_repeat_pct}% → ${i.post_repeat_pct}%</b></div>
          </div>`).join("")}
        </div>
      </div>`;
    STATE.charts.push(new Chart(document.getElementById("c-imp"), {
      type: "bar",
      data: { labels: d.iv.map(x => `${x.district_name} (${x.department_code})`), datasets: [
        { label: "Pre-Intervention Weekly Vol", data: d.iv.map(x => x.baseline_weekly_vol), backgroundColor: "#94A3B8" },
        { label: "Post-Intervention Weekly Vol", data: d.iv.map(x => x.post_weekly_vol), backgroundColor: "#047857" }
      ]}, options: { responsive: true, maintainAspectRatio: false }
    }));
  } else if (STATE.tab === "analyzer") {
    root.innerHTML = `
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <form id="triage-form" class="lg:col-span-5 bg-white border rounded-xl p-5 space-y-3 text-xs">
          <h3 class="text-base font-semibold">Live Bilingual NLP & PII Redaction Sandbox</h3>
          <textarea id="t-text" rows="4" class="w-full border rounded p-2">मेरा नाम रामप्रसाद यादव है, मोबाइल 9826012345, आधार 4512 8899 1122। ग्राम पिपरिया में पिछले 6 दिनों से 25 KVA ट्रांसफार्मर जला हुआ है और सिंचाई बंद है।</textarea>
          <div class="grid grid-cols-2 gap-2">
            <input id="t-dist" value="Morena" class="border rounded p-2" placeholder="District" />
            <input id="t-block" value="Ambah" class="border rounded p-2" placeholder="Block" />
            <input id="t-phone" value="9826012345" class="border rounded p-2" placeholder="Phone (Hashed Only)" />
            <input id="t-rep" type="number" value="2" class="border rounded p-2" />
          </div>
          <button type="submit" class="w-full py-2 bg-[#0F2942] text-white rounded font-semibold">Run Privacy-Safe AI Triage</button>
        </form>
        <div id="t-out" class="lg:col-span-7 bg-white border rounded-xl p-5 text-xs text-slate-500">Submit a Hindi/Hinglish/English complaint to inspect PII scrubbing, explainable routing, and nearest duplicates.</div>
      </div>`;
    document.getElementById("triage-form").onsubmit = async (e) => {
      e.preventDefault();
      const res = await api("/grievances/analyze", {
        method: "POST",
        body: JSON.stringify({
          raw_text: document.getElementById("t-text").value,
          district_name: document.getElementById("t-dist").value,
          block_name: document.getElementById("t-block").value,
          latitude: 26.7068, longitude: 78.2266,
          citizen_phone_optional: document.getElementById("t-phone").value,
          repeat_count: Number(document.getElementById("t-rep").value)
        })
      });
      document.getElementById("t-out").innerHTML = `
        <div class="space-y-3 text-slate-800">
          <div class="p-3 bg-emerald-50 border border-emerald-200 rounded"><b>PII Scrubbed (${res.pii_redaction_count} tokens masked) • Lang: ${res.language_detected}</b><div class="mt-1">${esc(res.redacted_text)}</div><div class="font-mono text-[10px] text-slate-500 mt-1">Token Hash: ${res.citizen_token_hash}</div></div>
          <div class="grid grid-cols-3 gap-2">
            <div class="p-2.5 border rounded">Dept: <b>${res.predicted_department}</b></div>
            <div class="p-2.5 border rounded">Conf: <b>${(res.confidence*100).toFixed(1)}%</b></div>
            <div class="p-2.5 border rounded">Urgency: <b>${res.urgency_level}</b></div>
          </div>
          <div class="p-3 bg-blue-50 border border-blue-200 rounded"><b>Explanation:</b> ${esc(res.classification_explanation)}</div>
          <div><b>Nearest Spatio-Temporal Matches:</b>${res.nearest_duplicates.map(m => `<div class="p-2 border rounded mt-1"><b>${m.grievance_id}</b> (${(m.semantic_similarity*100).toFixed(1)}%, ${m.geo_distance_km} km): ${esc(m.snippet)}</div>`).join("")}</div>
        </div>`;
    };
  } else if (STATE.tab === "audit") {
    root.innerHTML = `<div class="bg-white border rounded-xl p-5 overflow-x-auto"><h3 class="text-base font-semibold mb-3">Immutable Governance Audit Logs</h3><table class="w-full text-xs text-left"><thead class="bg-slate-100 uppercase"><tr><th class="p-2">ID</th><th class="p-2">Timestamp</th><th class="p-2">Actor</th><th class="p-2">Action</th><th class="p-2">Details</th></tr></thead><tbody class="divide-y">${d.logs.map(l => `<tr><td class="p-2 font-mono">#${l.audit_id}</td><td class="p-2 font-mono text-[11px]">${l.created_at}</td><td class="p-2 font-semibold">${l.actor_username} (${l.actor_role})</td><td class="p-2">${l.action_type}</td><td class="p-2 font-mono text-[11px]">${esc(JSON.stringify(l.details))}</td></tr>`).join("")}</tbody></table></div>`;
  }
}

window.openFb = async (recId) => {
  const decision = prompt("Enter oversight decision: ACCEPT, MODIFY, DEFER, or REJECT", "ACCEPT");
  if (!decision) return;
  const notes = prompt("Enter mandatory officer field notes for the audit log:", "Verified at district review; scheduling preventive field action.");
  if (!notes) return;
  await api("/feedback", {
    method: "POST",
    body: JSON.stringify({ recommendation_id: recId, decision: decision.toUpperCase(), usefulness_rating: 5, root_cause_accurate: true, officer_notes: notes, create_intervention: decision.toUpperCase() === "ACCEPT" })
  });
  await loadAll();
  renderTab();
};

function kpi(l, v, c) { return `<div class="bg-white border rounded-xl p-4"><div class="text-[11px] uppercase text-slate-500">${l}</div><div class="text-2xl font-bold mt-1 ${c}">${v}</div></div>`; }
function esc(s) { return String(s || "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }

if (STATE.token && STATE.user) { bootApp().catch(() => document.getElementById("btn-logout").click()); }
</script>
</body>
</html>
"""


async def index_page(_request):
    return HTMLResponse(DASHBOARD_HTML)


@asynccontextmanager
async def lifespan(_app):
    init_sqlite_and_pipeline()
    yield


app = Starlette(
    routes=[
        Route("/", index_page),
        Route("/api/v1/auth/login", api_login, methods=["POST"]),
        Route("/api/v1/dashboard/overview", api_overview),
        Route("/api/v1/grievances", api_grievances),
        Route("/api/v1/grievances/analyze", api_analyze, methods=["POST"]),
        Route("/api/v1/clusters", api_clusters),
        Route("/api/v1/duplicates", api_duplicates),
        Route("/api/v1/hotspots", api_hotspots),
        Route("/api/v1/alerts", api_alerts),
        Route("/api/v1/recommendations", api_recommendations),
        Route("/api/v1/feedback", api_feedback, methods=["POST"]),
        Route("/api/v1/interventions", api_interventions, methods=["GET", "POST"]),
        Route("/api/v1/audit-logs", api_audit_logs),
        Route("/api/v1/pipeline/rerun", api_rerun, methods=["POST"]),
    ],
    lifespan=lifespan,
)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
