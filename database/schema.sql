-- ============================================================================
-- Madhya Pradesh CM Helpline 181 - AI Grievance Intelligence & Preventive
-- Governance Platform
-- PostgreSQL 15+ Database Schema (De-identified, RBAC & Audit Compliant)
-- NOTE: Synthetic/De-identified schema for preventive analytics only.
--       No raw citizen PII (Aadhaar, raw phone, bank account) is persisted.
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- 1. Users & Role-Based Access Control (RBAC)
CREATE TABLE users (
    user_id         UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    username        VARCHAR(64) UNIQUE NOT NULL,
    full_name       VARCHAR(120) NOT NULL,
    password_hash   VARCHAR(255) NOT NULL,
    role            VARCHAR(32) NOT NULL CHECK (
                        role IN ('STATE_ANALYST', 'DEPT_OFFICER', 'DISTRICT_COLLECTOR', 'AUDITOR')
                    ),
    department_code VARCHAR(32),          -- Scoped for DEPT_OFFICER
    district_name   VARCHAR(64),          -- Scoped for DISTRICT_COLLECTOR
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Master Geography (Madhya Pradesh Districts & Blocks)
CREATE TABLE mp_locations (
    location_id     SERIAL PRIMARY KEY,
    district_name   VARCHAR(64) NOT NULL,
    block_name      VARCHAR(64) NOT NULL,
    division_name   VARCHAR(64) NOT NULL,
    latitude        DOUBLE PRECISION NOT NULL,
    longitude       DOUBLE PRECISION NOT NULL,
    population_est  INTEGER,
    UNIQUE (district_name, block_name)
);

-- 3. De-identified Grievance Records (Raw PII scrubbed before insert)
CREATE TABLE grievances (
    grievance_id        VARCHAR(32) PRIMARY KEY,   -- e.g., MP181-SYN-2026-0001
    citizen_token_hash  CHAR(64) NOT NULL,         -- Salted SHA-256 of phone; irreversible
    created_at          TIMESTAMPTZ NOT NULL,
    resolved_at         TIMESTAMPTZ,
    district_name       VARCHAR(64) NOT NULL,
    block_name          VARCHAR(64) NOT NULL,
    ward_or_village     VARCHAR(96),
    latitude            DOUBLE PRECISION NOT NULL,
    longitude           DOUBLE PRECISION NOT NULL,
    channel             VARCHAR(24) NOT NULL CHECK (channel IN ('181_CALL', 'WEB_PORTAL', 'MOBILE_APP', 'CM_JAN_DARSHAN')),
    language_detected   VARCHAR(16) NOT NULL CHECK (language_detected IN ('hi', 'en', 'hi-en')),
    raw_text_redacted   TEXT NOT NULL,             -- PII replaced with [PHONE], [AADHAAR], [NAME]
    normalized_text     TEXT NOT NULL,             -- Cleaned + transliterated + bilingual tokens
    pii_redaction_count INTEGER NOT NULL DEFAULT 0,
    department_code     VARCHAR(32) NOT NULL,      -- Official or predicted department
    predicted_dept      VARCHAR(32),
    dept_confidence     DOUBLE PRECISION,
    category            VARCHAR(64) NOT NULL,
    sub_category        VARCHAR(96),
    urgency_level       VARCHAR(16) NOT NULL CHECK (urgency_level IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    status              VARCHAR(24) NOT NULL CHECK (status IN ('OPEN', 'IN_PROGRESS', 'ESCALATED', 'RESOLVED', 'REOPENED')),
    is_repeat_grievance BOOLEAN NOT NULL DEFAULT FALSE,
    repeat_count        INTEGER NOT NULL DEFAULT 1,
    reopen_count        INTEGER NOT NULL DEFAULT 0,
    duplicate_group_id  VARCHAR(32),               -- Semantic duplicate cluster ID
    duplicate_score     DOUBLE PRECISION,
    cluster_id          INTEGER,                   -- Root-cause cluster ID
    embedding_json      JSONB,                     -- Serialized float vector (for portable PG/SQLite)
    is_synthetic        BOOLEAN NOT NULL DEFAULT TRUE,
    ingested_at         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_grievances_created_at ON grievances (created_at);
CREATE INDEX idx_grievances_district_dept ON grievances (district_name, department_code);
CREATE INDEX idx_grievances_cluster ON grievances (cluster_id);
CREATE INDEX idx_grievances_dup_group ON grievances (duplicate_group_id);
CREATE INDEX idx_grievances_repeat ON grievances (is_repeat_grievance);

-- 4. Duplicate Grievance Links (Explainable Similarity)
CREATE TABLE duplicate_links (
    link_id             UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    source_grievance_id VARCHAR(32) NOT NULL REFERENCES grievances(grievance_id) ON DELETE CASCADE,
    target_grievance_id VARCHAR(32) NOT NULL REFERENCES grievances(grievance_id) ON DELETE CASCADE,
    duplicate_group_id  VARCHAR(32) NOT NULL,
    semantic_similarity DOUBLE PRECISION NOT NULL,
    geo_distance_km     DOUBLE PRECISION NOT NULL,
    time_delta_hours    DOUBLE PRECISION NOT NULL,
    explanation         TEXT NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 5. Root-Cause Clusters (Unsupervised Discovery + Explainable Labeling)
CREATE TABLE root_cause_clusters (
    cluster_id          INTEGER PRIMARY KEY,
    cluster_label       VARCHAR(160) NOT NULL,
    department_code     VARCHAR(32) NOT NULL,
    primary_district    VARCHAR(64),
    top_keywords        JSONB NOT NULL,            -- Top bilingual c-TF-IDF terms
    grievance_count     INTEGER NOT NULL,
    repeat_rate         DOUBLE PRECISION NOT NULL,
    avg_resolution_days DOUBLE PRECISION,
    severity_score      DOUBLE PRECISION NOT NULL,
    representative_ids  JSONB NOT NULL,            -- Sample de-identified grievance IDs
    root_cause_summary  TEXT NOT NULL,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 6. Geospatial Hotspots
CREATE TABLE geospatial_hotspots (
    hotspot_id          SERIAL PRIMARY KEY,
    district_name       VARCHAR(64) NOT NULL,
    block_name          VARCHAR(64) NOT NULL,
    department_code     VARCHAR(32) NOT NULL,
    latitude            DOUBLE PRECISION NOT NULL,
    longitude           DOUBLE PRECISION NOT NULL,
    total_grievances    INTEGER NOT NULL,
    repeat_grievances   INTEGER NOT NULL,
    repeat_rate         DOUBLE PRECISION NOT NULL,
    gi_star_zscore      DOUBLE PRECISION NOT NULL, -- Getis-Ord Gi* spatial concentration score
    hotspot_tier        VARCHAR(16) NOT NULL CHECK (hotspot_tier IN ('CRITICAL', 'HIGH', 'MODERATE', 'LOW')),
    top_root_cause      VARCHAR(160),
    computed_at         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 7. Predictive Trend Alerts
CREATE TABLE predictive_alerts (
    alert_id            VARCHAR(32) PRIMARY KEY,
    district_name       VARCHAR(64) NOT NULL,
    department_code     VARCHAR(32) NOT NULL,
    category            VARCHAR(64) NOT NULL,
    baseline_weekly_avg DOUBLE PRECISION NOT NULL,
    current_weekly_cnt  INTEGER NOT NULL,
    predicted_next_week DOUBLE PRECISION NOT NULL,
    growth_pct          DOUBLE PRECISION NOT NULL,
    z_score             DOUBLE PRECISION NOT NULL,
    alert_severity      VARCHAR(16) NOT NULL CHECK (alert_severity IN ('WATCH', 'WARNING', 'URGENT')),
    rationale           TEXT NOT NULL,             -- Human-readable statistical explanation
    acknowledged_by     UUID REFERENCES users(user_id),
    acknowledged_at     TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 8. Explainable Preventive Recommendations (Advisory Only - Human-in-the-Loop)
CREATE TABLE preventive_recommendations (
    recommendation_id   VARCHAR(32) PRIMARY KEY,
    cluster_id          INTEGER REFERENCES root_cause_clusters(cluster_id),
    district_name       VARCHAR(64) NOT NULL,
    block_name          VARCHAR(64),
    department_code     VARCHAR(32) NOT NULL,
    title               VARCHAR(200) NOT NULL,
    recommended_action  TEXT NOT NULL,
    target_root_cause   TEXT NOT NULL,
    evidence_summary    JSONB NOT NULL,            -- Supporting metrics, keywords, hotspot z-score
    expected_reduction_pct DOUBLE PRECISION NOT NULL,
    confidence_score    DOUBLE PRECISION NOT NULL,
    advisory_only       BOOLEAN NOT NULL DEFAULT TRUE,   -- Governance invariant
    human_approval_req  BOOLEAN NOT NULL DEFAULT TRUE,   -- Never auto-executed
    status              VARCHAR(24) NOT NULL DEFAULT 'PENDING_REVIEW'
                        CHECK (status IN ('PENDING_REVIEW', 'ACCEPTED', 'MODIFIED', 'REJECTED', 'IN_EXECUTION', 'COMPLETED')),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 9. Officer Feedback (Human Oversight Loop)
CREATE TABLE officer_feedback (
    feedback_id         UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    recommendation_id   VARCHAR(32) NOT NULL REFERENCES preventive_recommendations(recommendation_id),
    officer_user_id     UUID NOT NULL REFERENCES users(user_id),
    officer_role        VARCHAR(32) NOT NULL,
    decision            VARCHAR(24) NOT NULL CHECK (decision IN ('ACCEPT', 'MODIFY', 'REJECT', 'DEFER')),
    usefulness_rating   INTEGER CHECK (usefulness_rating BETWEEN 1 AND 5),
    root_cause_accurate BOOLEAN NOT NULL,
    officer_notes       TEXT NOT NULL,
    modified_action     TEXT,
    submitted_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 10. Preventive Interventions & Impact Measurement (Before/After Tracking)
CREATE TABLE interventions (
    intervention_id     VARCHAR(32) PRIMARY KEY,
    recommendation_id   VARCHAR(32) REFERENCES preventive_recommendations(recommendation_id),
    district_name       VARCHAR(64) NOT NULL,
    block_name          VARCHAR(64),
    department_code     VARCHAR(32) NOT NULL,
    title               VARCHAR(200) NOT NULL,
    action_taken        TEXT NOT NULL,
    start_date          DATE NOT NULL,
    evaluation_date     DATE,
    baseline_weekly_vol DOUBLE PRECISION NOT NULL,
    post_weekly_vol     DOUBLE PRECISION,
    baseline_repeat_pct DOUBLE PRECISION NOT NULL,
    post_repeat_pct     DOUBLE PRECISION,
    volume_change_pct   DOUBLE PRECISION,
    repeat_reduction_pct DOUBLE PRECISION,
    impact_verdict      VARCHAR(32) CHECK (impact_verdict IN ('HIGH_IMPACT', 'MODERATE_IMPACT', 'NEUTRAL', 'NEEDS_REVIEW', 'MONITORING')),
    verified_by_user_id UUID REFERENCES users(user_id),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 11. Immutable Audit Logs (Privacy, Governance & Compliance)
CREATE TABLE audit_logs (
    audit_id            BIGSERIAL PRIMARY KEY,
    actor_user_id       UUID,
    actor_username      VARCHAR(64) NOT NULL,
    actor_role          VARCHAR(32) NOT NULL,
    action_type         VARCHAR(64) NOT NULL,      -- e.g. PIPELINE_RUN, PII_SCRUB, FEEDBACK_SUBMIT, LOGIN
    resource_type       VARCHAR(64) NOT NULL,
    resource_id         VARCHAR(64),
    details_json        JSONB NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_audit_logs_created_at ON audit_logs (created_at DESC);
CREATE INDEX idx_audit_logs_actor ON audit_logs (actor_username, action_type);

-- Governance Guardrail View: Prevent adverse automated actions
COMMENT ON TABLE preventive_recommendations IS
  'Strictly advisory service-delivery recommendations. Never triggers automated disciplinary or punitive action against citizens or officers.';
