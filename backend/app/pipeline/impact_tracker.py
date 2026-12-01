"""
Preventive Intervention & Impact Measurement Module.
Computes Before-vs-After weekly grievance volume, repeat-grievance rate,
and percentage reduction for tracked department interventions.
"""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List

import pandas as pd


def compute_intervention_impact(df: pd.DataFrame, intervention: Dict) -> Dict:
    """
    Evaluate an intervention's before-vs-after grievance trajectory
    using a +/- 45-day window around its start_date for its district & department.
    """
    work = df.copy()
    work["created_dt"] = pd.to_datetime(work["created_at"])

    start_dt = pd.to_datetime(intervention["start_date"])
    mask = (work["district_name"] == intervention["district_name"]) & (
        work["department_code"] == intervention["department_code"]
    )
    if intervention.get("block_name"):
        block_mask = mask & (work["block_name"] == intervention["block_name"])
        if int(block_mask.sum()) >= 6:
            mask = block_mask

    sub = work.loc[mask]
    pre = sub[(sub["created_dt"] >= start_dt - pd.Timedelta(days=45)) & (sub["created_dt"] < start_dt)]
    post = sub[(sub["created_dt"] >= start_dt) & (sub["created_dt"] <= start_dt + pd.Timedelta(days=45))]

    pre_weeks = max(1.0, 45.0 / 7.0)
    max_data_dt = work["created_dt"].max()
    actual_post_days = max(7.0, min(45.0, float((max_data_dt - start_dt).days or 7)))
    post_weeks = max(1.0, actual_post_days / 7.0)

    baseline_weekly = round(len(pre) / pre_weeks, 2) if len(pre) > 0 else float(intervention.get("baseline_weekly_vol", 4.5))
    post_weekly = round(len(post) / post_weeks, 2)

    baseline_rep_pct = round(float(pre["is_repeat_grievance"].astype(bool).mean()) * 100, 1) if len(pre) > 0 else float(intervention.get("baseline_repeat_pct", 55.0))
    post_rep_pct = round(float(post["is_repeat_grievance"].astype(bool).mean()) * 100, 1) if len(post) > 0 else 0.0

    vol_change_pct = round(((post_weekly - baseline_weekly) / max(0.1, baseline_weekly)) * 100, 1)
    rep_change_pct = round(((baseline_rep_pct - post_rep_pct) / max(1.0, baseline_rep_pct)) * 100, 1)

    if vol_change_pct <= -30.0 or rep_change_pct >= 30.0:
        verdict = "HIGH_IMPACT"
    elif vol_change_pct <= -12.0 or rep_change_pct >= 12.0:
        verdict = "MODERATE_IMPACT"
    elif len(post) < 2 and (max_data_dt - start_dt).days < 14:
        verdict = "MONITORING"
    elif vol_change_pct > 10.0:
        verdict = "NEEDS_REVIEW"
    else:
        verdict = "NEUTRAL"

    updated = dict(intervention)
    updated.update({
        "baseline_weekly_vol": baseline_weekly,
        "post_weekly_vol": post_weekly,
        "baseline_repeat_pct": baseline_rep_pct,
        "post_repeat_pct": post_rep_pct,
        "volume_change_pct": vol_change_pct,
        "repeat_reduction_pct": rep_change_pct,
        "impact_verdict": verdict,
        "pre_window_count": int(len(pre)),
        "post_window_count": int(len(post)),
    })
    return updated


def seed_initial_interventions(df: pd.DataFrame) -> List[Dict]:
    """Seed realistic preventive interventions (including historical Dewas Sonkatch success)."""
    seed_records = [
        {
            "intervention_id": "INT-2026-001",
            "recommendation_id": None,
            "district_name": "Dewas",
            "block_name": "Sonkatch",
            "department_code": "PHE",
            "title": "Pre-Winter Pipeline Joint Replacement & Handpump Rehabilitation (Sonkatch)",
            "action_taken": "Replaced 14 corroded riser assemblies and sealed 3.2 km main distribution joints across Gram Barkheda & Sonkatch.",
            "start_date": "2026-10-14",
            "evaluation_date": "2026-11-28",
        },
        {
            "intervention_id": "INT-2026-002",
            "recommendation_id": None,
            "district_name": "Bhopal",
            "block_name": "Huzur",
            "department_code": "URBAN",
            "title": "Ward LED Maintenance & GPS Waste Beat Synchronization",
            "action_taken": "Assigned dedicated twilight LED maintenance van and automated route check-ins for Ward 4 & Ward 11.",
            "start_date": "2026-11-05",
            "evaluation_date": "2026-11-28",
        },
        {
            "intervention_id": "INT-2026-003",
            "recommendation_id": None,
            "district_name": "Shahdol",
            "block_name": "Shahdol",
            "department_code": "SOCIAL_JUSTICE",
            "title": "Samagra-NPCI Aadhaar DBT Seeding Camp",
            "action_taken": "Joint Lead-Bank + Janpad KYC verification camp launched for stalled widow/old-age pension accounts.",
            "start_date": "2026-11-18",
            "evaluation_date": "2026-11-28",
        },
    ]
    return [compute_intervention_impact(df, item) for item in seed_records]
