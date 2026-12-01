"""
Geospatial Hotspot Analysis Module.
Computes block- and district-level grievance density, repeat-grievance rate,
and Getis-Ord Gi* local spatial concentration Z-scores using Haversine
inverse-distance weights across Madhya Pradesh blocks.
"""

from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd

from app.pipeline.duplicate_detector import haversine_km


def compute_geospatial_hotspots(df: pd.DataFrame, cluster_lookup: Dict[int, str] | None = None) -> List[Dict]:
    """Aggregate block+department hotspots and compute Getis-Ord Gi* spatial Z-scores."""
    if len(df) == 0:
        return []

    grouped = (
        df.groupby(["district_name", "block_name", "department_code"], as_index=False)
        .agg(
            latitude=("latitude", "mean"),
            longitude=("longitude", "mean"),
            total_grievances=("grievance_id", "count"),
            repeat_grievances=("is_repeat_grievance", lambda s: int(pd.Series(s).astype(bool).sum())),
            top_cluster=("cluster_id", lambda s: int(pd.Series(s).mode().iloc[0]) if len(s) else -1),
        )
    )

    grouped["repeat_rate"] = (grouped["repeat_grievances"] / grouped["total_grievances"]).round(3)

    # Weighted intensity = total_grievances * (1 + repeat_rate)
    x = (grouped["total_grievances"] * (1.0 + grouped["repeat_rate"])).to_numpy(dtype=float)
    n = len(grouped)
    lats = grouped["latitude"].to_numpy(dtype=float)
    lons = grouped["longitude"].to_numpy(dtype=float)

    if n < 3 or np.std(x) == 0:
        gi_scores = np.zeros(n, dtype=float)
    else:
        # Spatial weight matrix using inverse distance decay (cutoff 120 km)
        W = np.zeros((n, n), dtype=float)
        for i in range(n):
            for j in range(n):
                if i == j:
                    W[i, j] = 1.0
                else:
                    d = haversine_km(lats[i], lons[i], lats[j], lons[j])
                    if d <= 120.0:
                        W[i, j] = 1.0 / (1.0 + d / 25.0)

        x_bar = float(np.mean(x))
        s = float(np.std(x))
        gi_scores = np.zeros(n, dtype=float)
        for i in range(n):
            wi = W[i]
            sum_wi = float(np.sum(wi))
            sum_wi2 = float(np.sum(wi ** 2))
            num = float(np.sum(wi * x)) - x_bar * sum_wi
            denom_inner = (n * sum_wi2 - (sum_wi ** 2)) / max(1, n - 1)
            denom = s * np.sqrt(max(1e-9, denom_inner))
            gi_scores[i] = num / denom if denom > 0 else 0.0

    hotspots: List[Dict] = []
    for idx, row in grouped.iterrows():
        z = round(float(gi_scores[idx]), 2)
        total = int(row["total_grievances"])
        rep_rate = float(row["repeat_rate"])

        if (z >= 1.85 and total >= 8) or (total >= 14 and rep_rate >= 0.45):
            tier = "CRITICAL"
        elif z >= 1.0 or (total >= 9 and rep_rate >= 0.35):
            tier = "HIGH"
        elif total >= 5:
            tier = "MODERATE"
        else:
            tier = "LOW"

        cid = int(row["top_cluster"])
        top_rc = (cluster_lookup or {}).get(cid, f"{row['department_code']} recurring service issue")

        hotspots.append({
            "district_name": row["district_name"],
            "block_name": row["block_name"],
            "department_code": row["department_code"],
            "latitude": round(float(row["latitude"]), 5),
            "longitude": round(float(row["longitude"]), 5),
            "total_grievances": total,
            "repeat_grievances": int(row["repeat_grievances"]),
            "repeat_rate": rep_rate,
            "gi_star_zscore": z,
            "hotspot_tier": tier,
            "top_root_cause": top_rc,
        })

    hotspots.sort(key=lambda h: (h["total_grievances"] * (1 + h["repeat_rate"]), h["gi_star_zscore"]), reverse=True)
    return hotspots
