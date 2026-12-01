"""
End-to-End Verification Suite for MP CM Helpline 181 AI Pipeline.
Verifies PII redaction, bilingual Hindi/Hinglish/English NLP, classification accuracy,
semantic duplicate detection, root-cause clustering, Getis-Ord Gi* geospatial hotspots,
predictive surge alerts, explainable preventive recommendations (advisory-only invariant),
and before/after intervention impact measurement.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.pipeline.cleaner import hash_citizen_identifier, scrub_pii
from app.pipeline.nlp_engine import detect_language, normalize_bilingual_text
from app.pipeline.orchestrator import run_full_pipeline
from scripts.generate_synthetic_data import generate_synthetic_dataset


class TestMP181Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.csv_path = BACKEND_DIR / "data" / "synthetic_mp_181_grievances.csv"
        if not cls.csv_path.exists():
            generate_synthetic_dataset(cls.csv_path)
        cls.artifacts = run_full_pipeline(cls.csv_path)

    def test_pii_redaction_and_hashing(self) -> None:
        sample = "मेरा नाम रामप्रसाद यादव है, मोबाइल 9826012345, आधार 4512 8899 1122। ट्रांसफार्मर जला है।"
        res = scrub_pii(sample)
        self.assertGreaterEqual(res.redaction_count, 3)
        self.assertNotIn("9826012345", res.redacted_text)
        self.assertNotIn("4512 8899 1122", res.redacted_text)
        self.assertIn("[PHONE_REDACTED]", res.redacted_text)
        self.assertIn("[AADHAAR_REDACTED]", res.redacted_text)

        h1 = hash_citizen_identifier("9826012345")
        h2 = hash_citizen_identifier("+91 98260-12345")
        self.assertEqual(len(h1), 64)
        self.assertNotEqual(h1, "9826012345")
        self.assertTrue(h2.isalnum())

    def test_bilingual_language_detection_and_bridge(self) -> None:
        self.assertEqual(detect_language("ग्राम में बिजली ट्रांसफार्मर जला हुआ है"), "hi")
        self.assertEqual(detect_language("Gram me bijli transformer jala pada hai, pani nahi aa raha"), "hi-en")
        self.assertEqual(detect_language("Distribution transformer overloaded in Ward 4"), "en")

        norm_hi = normalize_bilingual_text("ट्रांसफार्मर जला है और गंदा पानी आ रहा है")
        self.assertIn("transformer", norm_hi)
        self.assertIn("water", norm_hi)

    def test_synthetic_dataset_and_classifier_accuracy(self) -> None:
        self.assertGreaterEqual(len(self.artifacts.df), 650)
        self.assertTrue(self.artifacts.df["is_synthetic"].all())
        self.assertGreater(self.artifacts.pii_scrubbed_records, 0)
        self.assertGreaterEqual(self.artifacts.classifier_metrics["cv_accuracy"], 0.90)

    def test_duplicates_and_root_cause_clusters(self) -> None:
        self.assertGreater(len(self.artifacts.duplicate_links), 5)
        self.assertGreaterEqual(len(self.artifacts.clusters), 8)
        for c in self.artifacts.clusters:
            self.assertTrue(len(c["top_keywords"]) > 0)
            self.assertIn("Cluster #", c["root_cause_summary"])

    def test_geospatial_hotspots_and_predictive_alerts(self) -> None:
        self.assertGreater(len(self.artifacts.hotspots), 10)
        critical_or_high = [h for h in self.artifacts.hotspots if h["hotspot_tier"] in ("CRITICAL", "HIGH")]
        self.assertGreater(len(critical_or_high), 0)

        self.assertGreater(len(self.artifacts.alerts), 0)
        morena_energy = [
            a for a in self.artifacts.alerts
            if a["district_name"] == "Morena" and a["department_code"] == "ENERGY"
        ]
        self.assertGreater(len(morena_energy), 0)

    def test_explainable_advisory_recommendations_and_impact(self) -> None:
        self.assertGreater(len(self.artifacts.recommendations), 0)
        for rec in self.artifacts.recommendations:
            self.assertTrue(rec["advisory_only"])
            self.assertTrue(rec["human_approval_req"])
            self.assertIn("explainability_note", rec["evidence_summary"])

        dewas_phe = next(
            (i for i in self.artifacts.interventions if i["district_name"] == "Dewas" and i["department_code"] == "PHE"),
            None,
        )
        self.assertIsNotNone(dewas_phe)
        self.assertLess(dewas_phe["volume_change_pct"], 0.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
