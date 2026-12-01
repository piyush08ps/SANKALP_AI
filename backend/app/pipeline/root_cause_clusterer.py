"""
Root-Cause Clustering Module.
Clusters grievances within each department using semantic embeddings +
AgglomerativeClustering, then extracts class-based TF-IDF (c-TF-IDF) bilingual
keywords, repeat rates, resolution times, and human-readable root-cause summaries.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering
from sklearn.feature_extraction.text import TfidfVectorizer

STOPWORDS_BILINGUAL = {
    "me", "hai", "nahi", "se", "ki", "ka", "ke", "ko", "aur", "par", "pe",
    "in", "of", "the", "and", "for", "to", "from", "with", "on", "is", "are",
    "was", "din", "mahine", "ward", "gram", "block", "tehsil", "district",
    "grievance", "complaint", "days", "week", "weeks", "months", "past",
    "में", "से", "की", "का", "के", "को", "और", "पर", "है", "हैं", "रहा", "रही",
    "पिछले", "गया", "हुआ", "हुई", "नहीं", "लिए", "भी", "हो",
}


def _extract_ctifdf_keywords(cluster_texts: List[str], all_cluster_docs: List[str], target_idx: int, top_k: int = 6) -> List[str]:
    """Extract distinctive bilingual keywords for a cluster against all clusters."""
    vec = TfidfVectorizer(ngram_range=(1, 2), max_features=1200)
    tfidf = vec.fit_transform(all_cluster_docs)
    names = vec.get_feature_names_out()
    scores = tfidf[target_idx].toarray()[0]
    order = np.argsort(scores)[::-1]

    picked: List[str] = []
    for idx in order:
        if scores[idx] <= 0:
            break
        term = str(names[idx]).strip()
        parts = term.split()
        if any(p in STOPWORDS_BILINGUAL for p in parts):
            continue
        if term not in picked:
            picked.append(term)
        if len(picked) >= top_k:
            break
    return picked or ["service delivery delay"]


def _human_cluster_label(dept: str, keywords: List[str], top_cat: str) -> str:
    """Create a concise governance-friendly root-cause cluster label."""
    kw_preview = ", ".join(keywords[:3])
    return f"{dept}: {top_cat} ({kw_preview})"


def discover_root_causes(
    df: pd.DataFrame,
    embeddings: np.ndarray,
    min_cluster_size: int = 8,
) -> Tuple[pd.DataFrame, List[Dict]]:
    """
    Cluster grievances per department into actionable root-cause clusters.
    Returns updated DataFrame with 'cluster_id' and list of cluster metadata dicts.
    """
    work = df.copy()
    work["cluster_id"] = -1

    if len(work) == 0:
        return work, []

    created_dt = pd.to_datetime(work["created_at"], errors="coerce")
    resolved_dt = pd.to_datetime(work["resolved_at"], errors="coerce")
    work["_res_days"] = (resolved_dt - created_dt).dt.total_seconds() / 86400.0

    raw_clusters: List[Dict] = []
    cluster_docs: List[str] = []
    cluster_id_seq = 1

    # Cluster within each department so root causes map cleanly to owning officers
    for dept, grp in work.groupby("department_code"):
        idxs = grp.index.to_numpy()
        n_dept = len(idxs)
        if n_dept < min_cluster_size:
            n_clusters = 1
        else:
            n_clusters = min(3, max(2, n_dept // 35))

        if n_clusters == 1:
            labels = np.zeros(n_dept, dtype=int)
        else:
            dept_emb = embeddings[idxs]
            clustering = AgglomerativeClustering(
                n_clusters=n_clusters,
                metric="cosine",
                linkage="average",
            )
            labels = clustering.fit_predict(dept_emb)

        for local_c in sorted(np.unique(labels)):
            member_positions = idxs[labels == local_c]
            cid = cluster_id_seq
            cluster_id_seq += 1
            work.loc[member_positions, "cluster_id"] = cid

            sub = work.loc[member_positions]
            merged_doc = " ".join(sub["normalized_text"].astype(str).tolist())
            cluster_docs.append(merged_doc)

            repeat_rate = float(sub["is_repeat_grievance"].astype(bool).mean())
            avg_res = sub["_res_days"].dropna()
            avg_res_days = round(float(avg_res.mean()), 1) if len(avg_res) > 0 else None
            primary_dist = str(sub["district_name"].mode().iloc[0])
            top_cat = str(sub["sub_category"].mode().iloc[0]) if "sub_category" in sub.columns else str(sub["category"].mode().iloc[0])

            crit_share = float(sub["urgency_level"].isin(["HIGH", "CRITICAL"]).mean())
            severity = round(
                min(100.0, (len(sub) * 0.45) + (repeat_rate * 45.0) + (crit_share * 25.0)),
                1,
            )

            raw_clusters.append({
                "cluster_id": cid,
                "department_code": str(dept),
                "primary_district": primary_dist,
                "top_sub_category": top_cat,
                "grievance_count": int(len(sub)),
                "repeat_rate": round(repeat_rate, 3),
                "avg_resolution_days": avg_res_days,
                "severity_score": severity,
                "representative_ids": sub["grievance_id"].head(4).tolist(),
                "sample_texts": sub["raw_text_redacted"].head(2).tolist(),
            })

    # Compute distinctive c-TF-IDF keywords across all discovered clusters
    for i, cmeta in enumerate(raw_clusters):
        kws = _extract_ctifdf_keywords([], cluster_docs, i, top_k=6)
        cmeta["top_keywords"] = kws
        cmeta["cluster_label"] = _human_cluster_label(
            cmeta["department_code"], kws, cmeta["top_sub_category"]
        )
        cmeta["root_cause_summary"] = (
            f"Cluster #{cmeta['cluster_id']} ({cmeta['department_code']}) concentrates "
            f"{cmeta['grievance_count']} grievances led by {cmeta['primary_district']} "
            f"around '{cmeta['top_sub_category']}', with {cmeta['repeat_rate']*100:.1f}% repeat filings "
            f"and bilingual drivers [{', '.join(kws[:4])}]."
        )

    raw_clusters.sort(key=lambda c: c["severity_score"], reverse=True)
    work = work.drop(columns=["_res_days"], errors="ignore")
    return work, raw_clusters
