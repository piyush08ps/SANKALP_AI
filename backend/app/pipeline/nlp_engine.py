"""
Hindi / Hinglish / English Bilingual NLP Engine.
- Detects script & language ('hi', 'hi-en', 'en').
- Normalizes text and bridges Hindi Devanagari + Romanized Hinglish terms
  into canonical bilingual semantic concepts for cross-lingual matching.
- Generates dense semantic embeddings using Sentence Transformers
  ('paraphrase-multilingual-MiniLM-L12-v2') when available, with a
  deterministic Scikit-learn TF-IDF + TruncatedSVD fallback for offline/CPU environments.
"""

from __future__ import annotations

import os
import re
from typing import Dict, List, Optional, Tuple

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
ALPHA_RE = re.compile(r"[A-Za-z]")
PUNCT_CLEAN_RE = re.compile(r"[^\w\s\u0900-\u097F]")

# Cross-lingual domain dictionary bridging Devanagari & Hinglish -> canonical English + domain tags
BILINGUAL_BRIDGE: Dict[str, str] = {
    # Energy
    "बिजली": "electricity power",
    "bijli": "electricity power",
    "ट्रांसफार्मर": "transformer distribution",
    "transformer": "transformer distribution",
    "वोल्टेज": "voltage",
    "बिल": "bill billing",
    "मीटर": "meter reading",
    "सिंचाई": "irrigation pump",
    "kheti": "agriculture irrigation",
    "andhera": "power outage blackout",
    # PHE / Water
    "पानी": "water drinking",
    "pani": "water drinking",
    "पेयजल": "drinking water",
    "नल": "tap water",
    "पाइपलाइन": "pipeline leakage",
    "pipeline": "pipeline leakage",
    "हैंडपंप": "handpump",
    "handpump": "handpump",
    "टंकी": "overhead water tank",
    "tanki": "overhead water tank",
    "गंदा": "contaminated dirty",
    "ganda": "contaminated dirty",
    "फूटने": "ruptured leakage",
    # Revenue
    "नामांतरण": "namantaran land mutation",
    "namantaran": "namantaran land mutation",
    "खसरा": "khasra land record",
    "सीमांकन": "seemankan land demarcation",
    "seemankan": "seemankan land demarcation",
    "पटवारी": "patwari revenue",
    "patwari": "patwari revenue",
    "तहसील": "tehsil revenue",
    "tehsil": "tehsil revenue",
    "जमीन": "land",
    "zameen": "land",
    # Panchayat & Urban
    "मनरेगा": "mgnrega wage employment",
    "mgnrega": "mgnrega wage employment",
    "मजदूरी": "wage payment",
    "आवास": "awas housing",
    "नाली": "drain drainage",
    "nali": "drain drainage",
    "सफाई": "sanitation cleaning",
    "safai": "sanitation cleaning",
    "कचरा": "garbage waste",
    "kachra": "garbage waste",
    "स्ट्रीट": "street light",
    "मवेशियों": "stray cattle",
    "pashuon": "stray cattle",
    # Agriculture
    "फसल": "crop fasal",
    "बीमा": "insurance bima",
    "यूरिया": "urea fertilizer",
    "खाद": "fertilizer khad",
    "khad": "fertilizer khad",
    "किसान": "farmer kisan",
    "kisan": "farmer kisan",
    "समिति": "cooperative society",
    # Health
    "स्वास्थ्य": "health hospital",
    "डॉक्टर": "doctor",
    "दवाइयां": "medicine stockout",
    "dawai": "medicine stockout",
    # Social Justice
    "पेंशन": "pension welfare",
    "pension": "pension welfare",
    "वृद्धावस्था": "old age pension",
    "vidhwa": "widow pension",
    "समग्र": "samagra id",
    "एनपीसीआई": "npci aadhaar seeding",
    "आधार": "aadhaar seeding",
}

HINGLISH_MARKERS = {
    "me", "hai", "nahi", "raha", "rahe", "hua", "hui", "din", "mahine",
    "pani", "bijli", "kharaab", "kharab", "jala", "pada", "ganda", "aa",
    "kisan", "khad", "dawai", "paisa", "nahi", "band", "bata", "karne",
    "pe", "par", "se", "ki", "ka", "ke", "wajah", "ruki", "galat",
}


def detect_language(text: str) -> str:
    """Detect whether grievance text is Hindi ('hi'), Hinglish ('hi-en'), or English ('en')."""
    if not text:
        return "en"
    dev_chars = len(DEVANAGARI_RE.findall(text))
    alpha_chars = len(ALPHA_RE.findall(text))
    total = max(1, dev_chars + alpha_chars)
    dev_ratio = dev_chars / total

    if dev_ratio >= 0.35:
        return "hi"

    tokens = set(re.findall(r"[a-z]+", text.lower()))
    hinglish_hits = len(tokens.intersection(HINGLISH_MARKERS))
    if hinglish_hits >= 2 or (dev_chars > 0 and alpha_chars > 0):
        return "hi-en"
    return "en"


def normalize_bilingual_text(text: str) -> str:
    """Clean punctuation and augment Hindi/Hinglish terms with cross-lingual concept tokens."""
    if not text:
        return ""
    # Remove redaction placeholders from keyword dominance while keeping clean tokens
    cleaned = re.sub(r"\[[A-Z_]+_REDACTED\]", " ", text)
    cleaned = PUNCT_CLEAN_RE.sub(" ", cleaned.lower())
    tokens = [t for t in cleaned.split() if len(t) > 1]

    expanded: List[str] = []
    for tok in tokens:
        expanded.append(tok)
        if tok in BILINGUAL_BRIDGE:
            expanded.extend(BILINGUAL_BRIDGE[tok].split())
    return " ".join(expanded)


class MultilingualEmbedder:
    """
    Produces L2-normalized semantic embeddings for bilingual grievances.
    Uses SentenceTransformer ('paraphrase-multilingual-MiniLM-L12-v2') if configured
    and available locally; otherwise uses deterministic TF-IDF + TruncatedSVD (LSA).
    """

    def __init__(self, backend: Optional[str] = None, model_name: Optional[str] = None, n_components: int = 96):
        self.requested_backend = backend or os.getenv("EMBEDDING_BACKEND", "auto")
        self.model_name = model_name or os.getenv("SENTENCE_MODEL_NAME", "paraphrase-multilingual-MiniLM-L12-v2")
        self.n_components = n_components
        self.active_backend = "tfidf_lsa"
        self._st_model = None
        self._vectorizer: Optional[TfidfVectorizer] = None
        self._svd: Optional[TruncatedSVD] = None

        if self.requested_backend in ("auto", "transformer"):
            try:
                from sentence_transformers import SentenceTransformer  # type: ignore

                self._st_model = SentenceTransformer(self.model_name, local_files_only=True)
                self.active_backend = f"sentence_transformer:{self.model_name}"
            except Exception:
                # Graceful offline/CPU fallback without failing the pipeline
                self._st_model = None
                self.active_backend = "tfidf_lsa"

    def fit_transform(self, normalized_texts: List[str], raw_texts: Optional[List[str]] = None) -> np.ndarray:
        """Fit embedder (if LSA) and return (N, D) L2-normalized float32 embeddings."""
        if self._st_model is not None:
            inputs = raw_texts or normalized_texts
            vecs = self._st_model.encode(inputs, normalize_embeddings=True, show_progress_bar=False)
            return np.asarray(vecs, dtype=np.float32)

        self._vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            max_features=3500,
            min_df=1,
            sublinear_tf=True,
        )
        tfidf = self._vectorizer.fit_transform(normalized_texts)
        n_comp = min(self.n_components, max(2, min(tfidf.shape) - 1))
        self._svd = TruncatedSVD(n_components=n_comp, random_state=42)
        dense = self._svd.fit_transform(tfidf)
        return normalize(dense, norm="l2").astype(np.float32)

    def transform(self, normalized_texts: List[str], raw_texts: Optional[List[str]] = None) -> np.ndarray:
        """Transform new texts into the same embedding space."""
        if self._st_model is not None:
            inputs = raw_texts or normalized_texts
            vecs = self._st_model.encode(inputs, normalize_embeddings=True, show_progress_bar=False)
            return np.asarray(vecs, dtype=np.float32)

        if self._vectorizer is None or self._svd is None:
            return self.fit_transform(normalized_texts, raw_texts)

        tfidf = self._vectorizer.transform(normalized_texts)
        dense = self._svd.transform(tfidf)
        return normalize(dense, norm="l2").astype(np.float32)
