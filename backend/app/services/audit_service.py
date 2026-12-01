"""Immutable Audit Logging Service for Governance & Compliance."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.db import AuditLogRecord


def log_audit_event(
    db: Session,
    actor_username: str,
    actor_role: str,
    action_type: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
) -> AuditLogRecord:
    """Append an immutable audit log record."""
    entry = AuditLogRecord(
        actor_username=actor_username,
        actor_role=actor_role,
        action_type=action_type,
        resource_type=resource_type,
        resource_id=resource_id,
        details_json=json.dumps(details or {}, ensure_ascii=False),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def list_audit_events(db: Session, limit: int = 100) -> List[Dict[str, Any]]:
    rows = (
        db.query(AuditLogRecord)
        .order_by(AuditLogRecord.audit_id.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "audit_id": r.audit_id,
            "actor_username": r.actor_username,
            "actor_role": r.actor_role,
            "action_type": r.action_type,
            "resource_type": r.resource_type,
            "resource_id": r.resource_id,
            "details": json.loads(r.details_json),
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
