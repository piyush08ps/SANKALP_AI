"""
End-to-End 11-Stage Grievance Intelligence Pipeline Orchestrator:
Complaint Data -> Cleaning -> NLP -> Classification -> Duplicate Detection ->
Root-Cause Clustering -> Geospatial Analysis -> Predictive Alerts ->
Preventive Recommendations -> Officer Feedback -> Impact Measurement.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from app.pipeline.classifier import BilingualComplaintClassifier
from app.pipeline.cleaner import scrub_pii
from app.pipeline.duplicate_detector import detect_duplicates
from app.pipeline.geospatial import compute_geospatial_hotspots
from app.pipeline.impact_tracker import seed_initial_interventions
from app.pipeline.nlp_engine import MultilingualEmbedder, detect_language, normalize_bilingual_text
from app.pipeline.predictor import detect_predictive_alerts
from app.pipeline.recommender import generate_recommendations
from app.pipeline.root_cause_clusterer import discover_root_causes


@dataclass
class PipelineArtifacts:
    df: pd.DataFrame
    embeddings: np.ndarray
    embedder: MultilingualEmbedder
    classifier: BilingualComplaintClassifier
    classifier_metrics: Dict[str, Any]
    duplicate_links: List[Dict]
    clusters: List[Dict]
    hotspots: List[Dict]
    alerts: List[Dict]
    recommendations: List[Dict]
    interventions: List[Dict]
    pii_scrubbed_records: int
    pii_total_tokens_masked: int
    last_run_at: str


def run_full_pipeline(csv_path: Path) -> PipelineArtifacts:
    """Execute the full analytical pipeline on the de-identified/synthetic CSV."""
    raw_df = pd.read_csv(csv_path)

    # Normalize booleans
    raw_df["is_repeat_grievance"] = raw_df["is_repeat_grievance"].astype(str).str.lower().isin(["true", "1", "yes"])
    raw_df["is_synthetic"] = raw_df["is_synthetic"].astype(str).str.lower().isin(["true", "1", "yes"])

    # Stage 1 & 2: Cleaning & PII Redaction
    redacted_texts: List[str] = []
    redaction_counts: List[int] = []
    langs: List[str] = []
    norm_texts: List[str] = []

    for txt in raw_df["raw_text"].astype(str).tolist():
        clean_res = scrub_pii(txt)
        redacted_texts.append(clean_res.redacted_text)
        redaction_counts.append(clean_res.redaction_count)
        langs.append(detect_language(clean_res.redacted_text))
        norm_texts.append(normalize_bilingual_text(clean_res.redacted_text))

    raw_df["raw_text_redacted"] = redacted_texts
    raw_df["pii_redaction_count"] = redaction_counts
    raw_df["language_detected"] = langs
    raw_df["normalized_text"] = norm_texts
    raw_df["department_code"] = raw_df["official_department"].astype(str)

    # Stage 3: Bilingual Embeddings
    embedder = MultilingualEmbedder()
    embeddings = embedder.fit_transform(norm_texts, redacted_texts)

    # Stage 4: Complaint Classification (Train + Explainable Predictions)
    classifier = BilingualComplaintClassifier()
    clf_metrics = classifier.fit(norm_texts, raw_df["department_code"].tolist())
    preds = classifier.predict_batch(norm_texts, raw_df["repeat_count"].astype(int).tolist())
    raw_df["predicted_dept"] = [p.predicted_department for p in preds]
    raw_df["dept_confidence"] = [p.confidence for p in preds]
    raw_df["classification_explanation"] = [p.explanation for p in preds]

    # Stage 5: Semantic Duplicate Detection
    raw_df, dup_links = detect_duplicates(raw_df, embeddings)

    # Stage 6: Root-Cause Clustering
    raw_df, clusters = discover_root_causes(raw_df, embeddings)
    cluster_lookup = {c["cluster_id"]: c["cluster_label"] for c in clusters}

    # Stage 7: Geospatial Hotspot Analysis
    hotspots = compute_geospatial_hotspots(raw_df, cluster_lookup=cluster_lookup)

    # Stage 8: Predictive Trend & Surge Alerts
    alerts = detect_predictive_alerts(raw_df)

    # Stage 9: Explainable Preventive Recommendations
    recommendations = generate_recommendations(clusters, hotspots, alerts)

    # Stage 10/11: Intervention Impact Baseline Evaluation
    interventions = seed_initial_interventions(raw_df)

    return PipelineArtifacts(
        df=raw_df,
        embeddings=embeddings,
        embedder=embedder,
        classifier=classifier,
        classifier_metrics={
            **clf_metrics,
            "embedding_backend": embedder.active_backend,
        },
        duplicate_links=dup_links,
        clusters=clusters,
        hotspots=hotspots,
        alerts=alerts,
        recommendations=recommendations,
        interventions=interventions,
        pii_scrubbed_records=int(sum(1 for c in redaction_counts if c > 0)),
        pii_total_tokens_masked=int(sum(redaction_counts)),
        last_run_at=datetime.now(timezone.utc).isoformat(),
    )
