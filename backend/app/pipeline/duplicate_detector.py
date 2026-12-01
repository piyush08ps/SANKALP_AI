"""
Semantic Duplicate & Repeat Grievance Pattern Detector.
Combines dense embedding cosine similarity with spatio-temporal proximity
(Haversine distance in km + time window in hours) to flag duplicate or
collective-impact complaints without penalizing citizens.
"""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two coordinates in kilometers."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def detect_duplicates(
    df: pd.DataFrame,
    embeddings: np.ndarray,
    similarity_threshold: float = 0.72,
    max_geo_km: float = 18.0,
    max_time_hours: float = 168.0,
) -> Tuple[pd.DataFrame, List[Dict]]:
    """
    Detect semantic duplicate complaints within the same district/department
    and spatio-temporal window. Returns updated DataFrame + link records.
    """
    work = df.copy()
    work["duplicate_group_id"] = None
    work["duplicate_score"] = 0.0

    n = len(work)
    if n == 0:
        return work, []

    created_ts = pd.to_datetime(work["created_at"]).astype("int64") // 10**9
    lats = work["latitude"].to_numpy(dtype=float)
    lons = work["longitude"].to_numpy(dtype=float)
    depts = work["department_code"].tolist()
    dists = work["district_name"].tolist()
    gids = work["grievance_id"].tolist()

    # Cosine similarity (embeddings are already L2-normalized)
    sim_matrix = embeddings @ embeddings.T

    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    links: List[Dict] = []
    # Bucket by (district, department) for fast O(k^2) intra-bucket comparison
    buckets: Dict[Tuple[str, str], List[int]] = {}
    for idx in range(n):
        buckets.setdefault((dists[idx], depts[idx]), []).append(idx)

    for (_dist, _dept), indices in buckets.items():
        if len(indices) < 2:
            continue
        for pos_i in range(len(indices)):
            i = indices[pos_i]
            for pos_j in range(pos_i + 1, len(indices)):
                j = indices[pos_j]
                sim = float(sim_matrix[i, j])
                if sim < similarity_threshold:
                    continue
                time_diff_hrs = abs(int(created_ts.iloc[i]) - int(created_ts.iloc[j])) / 3600.0
                if time_diff_hrs > max_time_hours:
                    continue
                dist_km = haversine_km(lats[i], lons[i], lats[j], lons[j])
                if dist_km > max_geo_km:
                    continue

                union(i, j)
                links.append({
                    "source_grievance_id": gids[i],
                    "target_grievance_id": gids[j],
                    "semantic_similarity": round(sim, 4),
                    "geo_distance_km": round(dist_km, 2),
                    "time_delta_hours": round(time_diff_hrs, 1),
                    "district_name": _dist,
                    "department_code": _dept,
                    "explanation": (
                        f"{sim * 100:.1f}% semantic match within {dist_km:.1f} km and "
                        f"{time_diff_hrs:.1f}h in {_dist} ({_dept}). Candidate for unified field fix."
                    ),
                    "_root_ref": i,
                })

    # Assign group IDs only to connected components with size >= 2
    comp_members: Dict[int, List[int]] = {}
    for idx in range(n):
        root = find(idx)
        comp_members.setdefault(root, []).append(idx)

    root_to_group: Dict[int, str] = {}
    group_counter = 1
    for root, members in sorted(comp_members.items(), key=lambda kv: -len(kv[1])):
        if len(members) >= 2:
            gid_label = f"DUP-{group_counter:03d}"
            root_to_group[root] = gid_label
            group_counter += 1
            for m in members:
                work.iloc[m, work.columns.get_loc("duplicate_group_id")] = gid_label

    # Compute max similarity score per record inside duplicate group
    for link in links:
        grp = root_to_group.get(find(link["_root_ref"]), "DUP-000")
        link["duplicate_group_id"] = grp
        del link["_root_ref"]

    for link in links:
        s_idx = work.index[work["grievance_id"] == link["source_grievance_id"]]
        t_idx = work.index[work["grievance_id"] == link["target_grievance_id"]]
        for r_idx in list(s_idx) + list(t_idx):
            cur = float(work.at[r_idx, "duplicate_score"] or 0.0)
            if link["semantic_similarity"] > cur:
                work.at[r_idx, "duplicate_score"] = link["semantic_similarity"]

    # Cap stored link list to highest-confidence 150 pairs for API responsiveness
    links.sort(key=lambda x: x["semantic_similarity"], reverse=True)
    return work, links[:150]
