"""Pydantic schemas for FastAPI request and response payloads."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=4, max_length=128)


class UserProfile(BaseModel):
    user_id: str
    username: str
    full_name: str
    role: str
    department_code: Optional[str] = None
    district_name: Optional[str] = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserProfile


class AnalyzeGrievanceRequest(BaseModel):
    raw_text: str = Field(..., min_length=8, max_length=2500)
    district_name: str = Field(..., min_length=2, max_length=64)
    block_name: str = Field(..., min_length=2, max_length=64)
    latitude: float = Field(..., ge=20.5, le=27.5)
    longitude: float = Field(..., ge=73.5, le=83.5)
    citizen_phone_optional: Optional[str] = Field(default=None, description="Never stored raw; hashed immediately if provided")
    repeat_count: int = Field(default=1, ge=1, le=20)


class AnalyzeGrievanceResponse(BaseModel):
    is_synthetic_demo: bool = True
    redacted_text: str
    pii_redaction_count: int
    pii_types_masked: List[str]
    citizen_token_hash: str
    language_detected: str
    normalized_text: str
    predicted_department: str
    confidence: float
    urgency_level: str
    top_contributing_terms: List[str]
    classification_explanation: str
    nearest_duplicates: List[Dict[str, Any]]
    matching_cluster: Optional[Dict[str, Any]] = None
    advisory_recommendation: Optional[Dict[str, Any]] = None
    governance_notice: str


class OfficerFeedbackRequest(BaseModel):
    recommendation_id: str = Field(..., min_length=3, max_length=32)
    decision: str = Field(..., pattern="^(ACCEPT|MODIFY|REJECT|DEFER)$")
    usefulness_rating: int = Field(..., ge=1, le=5)
    root_cause_accurate: bool
    officer_notes: str = Field(..., min_length=4, max_length=1200)
    modified_action: Optional[str] = Field(default=None, max_length=1200)
    create_intervention: bool = False
    intervention_start_date: Optional[str] = None


class InterventionCreateRequest(BaseModel):
    recommendation_id: Optional[str] = None
    district_name: str
    block_name: Optional[str] = None
    department_code: str
    title: str = Field(..., min_length=5, max_length=200)
    action_taken: str = Field(..., min_length=8, max_length=1500)
    start_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
