"""
Database Persistence Layer (PostgreSQL + SQLite Portable via SQLAlchemy 2.0).
Stores RBAC users, officer feedback, recommendation review statuses,
tracked interventions, and immutable governance audit logs.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Generator

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import DATABASE_URL


class Base(DeclarativeBase):
    pass


class UserRecord(Base):
    __tablename__ = "users"

    user_id = Column(String(64), primary_key=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    full_name = Column(String(120), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(32), nullable=False)  # STATE_ANALYST, DEPT_OFFICER, DISTRICT_COLLECTOR, AUDITOR
    department_code = Column(String(32), nullable=True)
    district_name = Column(String(64), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class RecommendationStateRecord(Base):
    __tablename__ = "recommendation_states"

    recommendation_id = Column(String(32), primary_key=True)
    status = Column(String(32), nullable=False, default="PENDING_REVIEW")
    updated_by = Column(String(64), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class OfficerFeedbackRecord(Base):
    __tablename__ = "officer_feedback"

    feedback_id = Column(String(64), primary_key=True)
    recommendation_id = Column(String(32), nullable=False, index=True)
    officer_username = Column(String(64), nullable=False)
    officer_role = Column(String(32), nullable=False)
    decision = Column(String(24), nullable=False)  # ACCEPT, MODIFY, REJECT, DEFER
    usefulness_rating = Column(Integer, nullable=False)
    root_cause_accurate = Column(Boolean, nullable=False)
    officer_notes = Column(Text, nullable=False)
    modified_action = Column(Text, nullable=True)
    submitted_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class InterventionRecord(Base):
    __tablename__ = "interventions"

    intervention_id = Column(String(32), primary_key=True)
    recommendation_id = Column(String(32), nullable=True)
    district_name = Column(String(64), nullable=False)
    block_name = Column(String(64), nullable=True)
    department_code = Column(String(32), nullable=False)
    title = Column(String(200), nullable=False)
    action_taken = Column(Text, nullable=False)
    start_date = Column(String(20), nullable=False)
    evaluation_date = Column(String(20), nullable=True)
    baseline_weekly_vol = Column(Float, nullable=False, default=0.0)
    baseline_repeat_pct = Column(Float, nullable=False, default=0.0)
    verified_by_username = Column(String(64), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class AuditLogRecord(Base):
    __tablename__ = "audit_logs"

    audit_id = Column(Integer, primary_key=True, autoincrement=True)
    actor_username = Column(String(64), nullable=False, index=True)
    actor_role = Column(String(32), nullable=False)
    action_type = Column(String(64), nullable=False, index=True)
    resource_type = Column(String(64), nullable=False)
    resource_id = Column(String(64), nullable=True)
    details_json = Column(Text, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


is_sqlite = DATABASE_URL.startswith("sqlite")
connect_args = {"check_same_thread": False} if is_sqlite else {}
engine_kwargs = {"connect_args": connect_args, "future": True, "pool_pre_ping": True}
if not is_sqlite:
    engine_kwargs["pool_recycle"] = 300
engine = create_engine(DATABASE_URL, **engine_kwargs)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
