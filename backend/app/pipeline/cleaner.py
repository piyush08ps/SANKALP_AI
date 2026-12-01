"""
Privacy & Data Cleaning Module.
Redacts citizen PII (mobile numbers, Aadhaar-like digits, emails, names, bank/IFSC)
before persistence or ML processing, and generates irreversible salted hashes
for repeat-grievance linking.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import List, Tuple

PHONE_PATTERN = re.compile(r"(?:\+?91[-\s]?)?[6-9]\d{9}\b")
AADHAAR_PATTERN = re.compile(r"\b\d{4}[-\s]?\d{4}[-\s]?\d{4}\b")
EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
IFSC_PATTERN = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")
EN_NAME_PREFIX = re.compile(r"(?i)\b(?:Applicant|Name|Complainant)\s*[:\-]?\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})")
HI_NAME_PREFIX = re.compile(r"मेरा नाम\s+([^\s,।]+(?:\s+[^\s,।]+){0,2})\s+है")
WHITESPACE_PATTERN = re.compile(r"\s+")


@dataclass
class CleaningResult:
    redacted_text: str
    redaction_count: int
    redaction_types: List[str]


def scrub_pii(raw_text: str) -> CleaningResult:
    """Strip personal identifiers from Hindi/Hinglish/English grievance text."""
    if not raw_text:
        return CleaningResult(redacted_text="", redaction_count=0, redaction_types=[])

    text = raw_text.strip()
    total_count = 0
    found_types: List[str] = []

    def _sub(pattern: re.Pattern, replacement: str, label: str, s: str) -> str:
        nonlocal total_count
        new_s, n = pattern.subn(replacement, s)
        if n > 0:
            total_count += n
            found_types.append(label)
        return new_s

    text = _sub(AADHAAR_PATTERN, "[AADHAAR_REDACTED]", "AADHAAR", text)
    text = _sub(PHONE_PATTERN, "[PHONE_REDACTED]", "PHONE", text)
    text = _sub(EMAIL_PATTERN, "[EMAIL_REDACTED]", "EMAIL", text)
    text = _sub(IFSC_PATTERN, "[IFSC_REDACTED]", "IFSC", text)

    # Mask explicit name declarations while preserving surrounding context
    if HI_NAME_PREFIX.search(text):
        text, n = HI_NAME_PREFIX.subn("मेरा नाम [NAME_REDACTED] है", text)
        total_count += n
        found_types.append("NAME_HI")

    if EN_NAME_PREFIX.search(text):
        text, n = EN_NAME_PREFIX.subn("Applicant [NAME_REDACTED]", text)
        total_count += n
        found_types.append("NAME_EN")

    text = WHITESPACE_PATTERN.sub(" ", text).strip()
    return CleaningResult(
        redacted_text=text,
        redaction_count=total_count,
        redaction_types=found_types,
    )


def hash_citizen_identifier(identifier: str, salt: str = "mp181-synthetic-salt-2026") -> str:
    """Irreversible salted SHA-256 token for repeat grievance tracking."""
    cleaned = re.sub(r"\D", "", identifier or "") or (identifier or "anonymous")
    return hashlib.sha256(f"{salt}:{cleaned}".encode("utf-8")).hexdigest()


def clean_and_validate_record(raw_text: str) -> Tuple[str, int, List[str]]:
    """Convenience wrapper returning (redacted_text, redaction_count, types)."""
    res = scrub_pii(raw_text)
    return res.redacted_text, res.redaction_count, res.redaction_types
