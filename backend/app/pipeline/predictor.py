"""
Predictive Trend & Surge Alert Engine.
Uses weekly time-series resampling per (district, department, category),
EWMA + rolling baseline mean/std, linear trend slope, and Z-score anomaly
detection to surface emerging grievance surges early for preventive response.
"""

from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd


def detect_predictive_alerts(df: pd.DataFrame, min_current_week: int = 4) -> List[Dict]:
    """
    Identify district+department+category streams exhibiting statistically
    significant upward momentum or surge over their historical baseline.
    """
    if len(df) == 0:
        return []

    work = df.copy()
    work["created_dt"] = pd.to_datetime(work["created_at"])
    max_dt = work["created_dt"].max()
    # Align 7-day rolling windows backwards from the latest timestamp
    work["week_idx"] = ((max_dt - work["created_dt"]).dt.total_seconds() // (7 * 86400)).astype(int)
    max_week = int(work["week_idx"].max())
    if max_week < 2:
        return []

    alerts: List[Dict] = []
    alert_seq = 1

    grouped = work.groupby(["district_name", "department_code", "category"])
    for (dist, dept, cat), grp in grouped:
        # Build chronological weekly counts: week_idx 0 is the most recent 7 days
        counts_by_age = grp["week_idx"].value_counts().to_dict()
        # Oldest to newest (e.g., last 10 weeks)
        window_weeks = min(12, max_week + 1)
        series = np.array([counts_by_age.get(w, 0) for w in range(window_weeks - 1, -1, -1)], dtype=float)

        current_cnt = int(series[-1])
        if current_cnt < min_current_week:
            continue

        baseline_series = series[:-1]
        baseline_avg = float(np.mean(baseline_series)) if len(baseline_series) > 0 else 0.0
        baseline_std = float(np.std(baseline_series)) if len(baseline_series) > 1 else 0.5
        effective_std = max(0.75, baseline_std)

        z_score = (current_cnt - baseline_avg) / effective_std
        growth_pct = ((current_cnt - max(0.5, baseline_avg)) / max(0.5, baseline_avg)) * 100.0

        # Linear slope over last 4 weeks
        recent = series[-min(4, len(series)):]
        x_ax = np.arange(len(recent), dtype=float)
        slope = float(np.polyfit(x_ax, recent, 1)[0]) if len(recent) >= 2 else 0.0

        # EWMA forecast for next 7 days
        ewma = float(pd.Series(series).ewm(alpha=0.45, adjust=False).mean().iloc[-1])
        predicted_next = max(1.0, round(ewma + max(0.0, slope * 0.65), 1))

        if z_score < 1.35 and growth_pct < 75.0:
            continue

        if z_score >= 2.8 or (current_cnt >= 10 and growth_pct >= 180):
            severity = "URGENT"
        elif z_score >= 1.9 or growth_pct >= 110:
            severity = "WARNING"
        else:
            severity = "WATCH"

        alerts.append({
            "alert_id": f"ALT-2026-{alert_seq:03d}",
            "district_name": dist,
            "department_code": dept,
            "category": cat,
            "baseline_weekly_avg": round(baseline_avg, 2),
            "current_weekly_cnt": current_cnt,
            "predicted_next_week": predicted_next,
            "growth_pct": round(growth_pct, 1),
            "z_score": round(z_score, 2),
            "weekly_slope": round(slope, 2),
            "alert_severity": severity,
            "rationale": (
                f"Weekly volume in {dist} ({dept} - {cat}) rose to {current_cnt} vs. "
                f"{baseline_avg:.1f}/wk historical baseline (+{growth_pct:.0f}%, Z={z_score:.2f}, "
                f"4-week slope {slope:+.2f}/wk). Projected next week: {predicted_next}."
            ),
        })
        alert_seq += 1

    severity_rank = {"URGENT": 3, "WARNING": 2, "WATCH": 1}
    alerts.sort(key=lambda a: (severity_rank[a["alert_severity"]], a["z_score"]), reverse=True)
    return alerts
