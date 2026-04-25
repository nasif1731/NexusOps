-- PostgreSQL initialization script for NexusOps
-- This script sets up the database schema and initial configuration

-- Create database (if not exists)
-- Run this as superuser: createdb -U postgres nexusops

-- Create schemas
CREATE SCHEMA IF NOT EXISTS nexusops;
CREATE SCHEMA IF NOT EXISTS audit;

-- Create extension for UUID support
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- Set default search path
ALTER DATABASE nexusops SET search_path = 'public,nexusops';

-- Grant permissions
GRANT USAGE ON SCHEMA nexusops TO nexusops;
GRANT USAGE ON SCHEMA audit TO nexusops;
GRANT CREATE ON SCHEMA nexusops TO nexusops;

-- Create incident table
CREATE TABLE IF NOT EXISTS nexusops.incidents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    incident_id VARCHAR(255) NOT NULL UNIQUE,
    telemetry_event JSONB,
    status VARCHAR(50) NOT NULL DEFAULT 'detecting',
    severity VARCHAR(20) NOT NULL,
    summary TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMP,
    created_by VARCHAR(255),
    incident_metadata JSONB DEFAULT '{}'
);

-- Create indexes for incidents table
CREATE INDEX IF NOT EXISTS idx_incident_incident_id ON nexusops.incidents(incident_id);
CREATE INDEX IF NOT EXISTS idx_incident_status ON nexusops.incidents(status);
CREATE INDEX IF NOT EXISTS idx_incident_created_at ON nexusops.incidents(created_at);
CREATE INDEX IF NOT EXISTS idx_incident_severity ON nexusops.incidents(severity);

-- Create thread_messages table
CREATE TABLE IF NOT EXISTS nexusops.thread_messages (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    incident_id VARCHAR(255) NOT NULL,
    discord_message_id BIGINT,
    discord_channel_id BIGINT,
    thread_id VARCHAR(255),
    message_type VARCHAR(50),
    content TEXT,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (incident_id) REFERENCES nexusops.incidents(incident_id)
);

-- Create indexes for thread_messages table
CREATE INDEX IF NOT EXISTS idx_messages_incident_id ON nexusops.thread_messages(incident_id);
CREATE INDEX IF NOT EXISTS idx_messages_discord_message_id ON nexusops.thread_messages(discord_message_id);
CREATE INDEX IF NOT EXISTS idx_messages_message_type ON nexusops.thread_messages(message_type);
CREATE INDEX IF NOT EXISTS idx_messages_created_at ON nexusops.thread_messages(created_at);

-- Create approvals table
CREATE TABLE IF NOT EXISTS nexusops.approvals (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    incident_id VARCHAR(255) NOT NULL,
    approval_type VARCHAR(50) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    approver_name VARCHAR(255),
    approval_reason TEXT,
    approval_method VARCHAR(50),
    discord_reaction_emoji VARCHAR(10),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    approved_at TIMESTAMP,
    rejected_at TIMESTAMP,
    metadata JSONB DEFAULT '{}',
    FOREIGN KEY (incident_id) REFERENCES nexusops.incidents(incident_id)
);

-- Create indexes for approvals table
CREATE INDEX IF NOT EXISTS idx_approvals_incident_id ON nexusops.approvals(incident_id);
CREATE INDEX IF NOT EXISTS idx_approvals_status ON nexusops.approvals(status);
CREATE INDEX IF NOT EXISTS idx_approvals_approval_type ON nexusops.approvals(approval_type);
CREATE INDEX IF NOT EXISTS idx_approvals_created_at ON nexusops.approvals(created_at);

-- Create audit_logs table
CREATE TABLE IF NOT EXISTS audit.logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    incident_id VARCHAR(255) NOT NULL,
    action VARCHAR(255) NOT NULL,
    actor VARCHAR(255),
    actor_type VARCHAR(50),
    previous_state JSONB,
    new_state JSONB,
    previous_hash VARCHAR(64),
    content_hash VARCHAR(64) NOT NULL,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for audit.logs table
CREATE INDEX IF NOT EXISTS idx_audit_incident_id ON audit.logs(incident_id);
CREATE INDEX IF NOT EXISTS idx_audit_action ON audit.logs(action);
CREATE INDEX IF NOT EXISTS idx_audit_created_at ON audit.logs(created_at);
CREATE INDEX IF NOT EXISTS idx_audit_content_hash ON audit.logs(content_hash);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_incidents_status_created ON nexusops.incidents(status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_incidents_severity_status ON nexusops.incidents(severity, status);
CREATE INDEX IF NOT EXISTS idx_incidents_created_at ON nexusops.incidents(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_approvals_incident_status ON nexusops.approvals(incident_id, status);
CREATE INDEX IF NOT EXISTS idx_audit_logs_incident_created ON audit.logs(incident_id, created_at DESC);

-- Create view for active incidents
CREATE OR REPLACE VIEW nexusops.active_incidents AS
SELECT 
    id,
    incident_id,
    status,
    severity,
    summary,
    created_at,
    updated_at,
    EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - created_at)) as duration_seconds
FROM nexusops.incidents
WHERE status NOT IN ('resolved', 'closed')
ORDER BY created_at DESC;

-- Create view for recent audit trail
CREATE OR REPLACE VIEW audit.recent_trail AS
SELECT 
    id,
    incident_id,
    action,
    actor,
    actor_type,
    new_state,
    created_at
FROM audit.logs
WHERE created_at > CURRENT_TIMESTAMP - INTERVAL '7 days'
ORDER BY created_at DESC;

-- Grant table permissions to application user
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA nexusops TO nexusops;
GRANT SELECT, INSERT ON ALL TABLES IN SCHEMA audit TO nexusops;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA nexusops TO nexusops;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA audit TO nexusops;

-- Create function for updated_at timestamp
CREATE OR REPLACE FUNCTION nexusops.update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Create triggers for updated_at
CREATE TRIGGER update_incidents_updated_at BEFORE UPDATE ON nexusops.incidents
    FOR EACH ROW EXECUTE FUNCTION nexusops.update_updated_at_column();

CREATE TRIGGER update_thread_messages_updated_at BEFORE UPDATE ON nexusops.thread_messages
    FOR EACH ROW EXECUTE FUNCTION nexusops.update_updated_at_column();

CREATE TRIGGER update_approvals_updated_at BEFORE UPDATE ON nexusops.approvals
    FOR EACH ROW EXECUTE FUNCTION nexusops.update_updated_at_column();

-- Commit
COMMIT;
