"""
Security, JWT Authentication & Role-Based Access Control (RBAC).
Implements stdlib PBKDF2-HMAC-SHA256 password hashing and HMAC-SHA256 JWT tokens.
Roles:
- STATE_ANALYST: Full statewide preventive intelligence view + pipeline rerun
- DEPT_OFFICER: Scoped to assigned department_code; submits feedback & interventions
- DISTRICT_COLLECTOR: Scoped to assigned district_name; reviews alerts & interventions
- AUDITOR: Read-only access to statewide metrics & full immutable audit logs
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
import uuid
from dataclasses import dataclass
from typing import Iterable, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import APP_SECRET_KEY, TOKEN_EXPIRE_MINUTES
from app.db import UserRecord, get_db

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthUser:
    user_id: str
    username: str
    full_name: str
    role: str
    department_code: Optional[str] = None
    district_name: Optional[str] = None


def hash_password(password: str) -> str:
    salt = os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return f"pbkdf2_sha256${salt}${dk}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, salt, expected = stored_hash.split("$", 2)
        if algo != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(s: str) -> bytes:
    padding = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + padding)


def create_access_token(user: AuthUser) -> str:
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    now = int(time.time())
    payload_dict = {
        "sub": user.username,
        "uid": user.user_id,
        "name": user.full_name,
        "role": user.role,
        "dept": user.department_code,
        "dist": user.district_name,
        "iat": now,
        "exp": now + TOKEN_EXPIRE_MINUTES * 60,
    }
    payload = _b64url_encode(json.dumps(payload_dict).encode("utf-8"))
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = hmac.new(APP_SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> AuthUser:
    try:
        header_b64, payload_b64, sig_b64 = token.split(".", 2)
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = hmac.new(APP_SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
        actual_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, actual_sig):
            raise ValueError("Invalid token signature")
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            raise ValueError("Token expired")
        return AuthUser(
            user_id=payload["uid"],
            username=payload["sub"],
            full_name=payload["name"],
            role=payload["role"],
            department_code=payload.get("dept"),
            district_name=payload.get("dist"),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Authentication failed: {exc}",
        ) from exc


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> AuthUser:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token. Please authenticate at /api/v1/auth/login.",
        )
    return decode_access_token(credentials.credentials)


def require_roles(allowed_roles: Iterable[str]):
    allowed = set(allowed_roles)

    def _dependency(user: AuthUser = Depends(get_current_user)) -> AuthUser:
        if user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' is not permitted for this action. Allowed: {sorted(allowed)}",
            )
        return user

    return _dependency


def seed_demo_users(db: Session) -> None:
    """Seed four RBAC demo accounts for state, department, district, and audit oversight."""
    demo_accounts = [
        ("state_analyst", "Dr. Ananya Sharma (CM 181 State Nodal)", "MP181@StateDemo", "STATE_ANALYST", None, None),
        ("energy_officer", "Rajesh Verma (Nodal Officer - Energy)", "MP181@EnergyDemo", "DEPT_OFFICER", "ENERGY", None),
        ("phe_officer", "Meera Patel (Nodal Officer - PHE Water)", "MP181@PheDemo", "DEPT_OFFICER", "PHE", None),
        ("morena_collector", "District Collectorate Morena", "MP181@MorenaDemo", "DISTRICT_COLLECTOR", None, "Morena"),
        ("audit_officer", "Comptroller & Governance Auditor", "MP181@AuditDemo", "AUDITOR", None, None),
    ]
    for username, full_name, pwd, role, dept, dist in demo_accounts:
        existing = db.query(UserRecord).filter(UserRecord.username == username).first()
        if not existing:
            db.add(
                UserRecord(
                    user_id=str(uuid.uuid4()),
                    username=username,
                    full_name=full_name,
                    password_hash=hash_password(pwd),
                    role=role,
                    department_code=dept,
                    district_name=dist,
                    is_active=True,
                )
            )
    db.commit()
