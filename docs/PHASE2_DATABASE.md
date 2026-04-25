# Phase 2: Database & Persistence - Implementation Guide

## Overview

Phase 2 extends the Phase 1 ChatOps foundation with database persistence, enabling:
- **Immutable Audit Trails**: SHA256 hash-chained audit logs
- **Incident Tracking**: Store incidents, messages, approvals, and decisions
- **Context Persistence**: Thread history survives service restarts
- **Compliance**: Complete audit trail for incident response investigations

## Database Architecture

### Schema

```
┌─────────────────┐
│   Incidents     │ (incident_id, status, channel_id, metadata)
├─────────────────┤
│ ├─ Messages     │ (message_id, content, author, platform)
│ ├─ Approvals    │ (approval_id, approver, approval_type)
│ └─ AuditLogs    │ (audit_id, action_type, record_hash, previous_hash)
└─────────────────┘
```

### Models

**Incident**
- `incident_id` (PK): UUID for incident
- `channel_id`: Discord/Slack channel ID
- `thread_id`: Thread/conversation ID
- `status`: detecting → proposed → approved → executed → resolved → closed
- `created_at`, `updated_at`: Timestamps
- `metadata`: JSON for custom data

**ThreadMessage**
- `message_id` (PK): Platform message ID
- `incident_id` (FK): Links to incident
- `author`: Message author (user name or 'bot')
- `platform`: 'discord' | 'slack'
- `content`: Message text
- `timestamp`: When message was sent
- `reaction_count`: Number of reactions

**Approval**
- `approval_id` (PK): UUID
- `incident_id` (FK): Links to incident
- `approver_user_id`: User who approved
- `approver_name`: Human name of approver
- `approval_type`: 'emoji' | 'command' | 'rejection' | 'timeout'
- `approved_at`: Timestamp
- `metadata`: JSON (emoji, command details, reason)

**AuditLog** (Immutable)
- `audit_id` (PK): UUID
- `incident_id`: Links to incident
- `action_type`: 'created' | 'proposal' | 'approval' | 'execution' | 'rejection' | 'timeout'
- `actor`: User ID or 'bot'
- `actor_name`: Human name
- `timestamp`: When action occurred
- `details`: JSON with action-specific info
- `previous_hash`: SHA256 of previous record (chain of custody)
- `record_hash`: SHA256 of this record (immutability)

## Setup Instructions

### 1. Install Database Dependencies

SQLAlchemy and asyncpg are already in your dependencies. Verify:

```bash
pip install -e ".[chatops,dev]"
```

### 2. Initialize Database

For SQLite (development):

```python
from nexusops.chatops.db.config import get_db_manager
from nexusops.chatops.db import init_db

# Initialize database
db_manager = get_db_manager()
db_manager.init_db()
```

Or from CLI:

```bash
python -c "
from nexusops.chatops.db.config import get_db_manager
db = get_db_manager()
db.init_db()
print('✅ Database initialized')
"
```

This creates `nexusops_chatops.db` in the project root.

### 3. Database Configuration

Add to `.env`:

```bash
# Development (SQLite)
DATABASE_URL=sqlite:///nexusops_chatops.db

# Production (PostgreSQL) - Phase 2.2
# DATABASE_URL=postgresql://user:pass@localhost:5432/nexusops_chatops
# SQL_ECHO=false
```

## Usage Examples

### Create an Incident

```python
from nexusops.chatops.db.config import get_session
from nexusops.chatops.db.service import IncidentService

session = get_session()
incident_service = IncidentService(session)

incident = incident_service.create_incident(
    incident_id="inc-prod-001",
    channel_id="1234567890",  # Discord channel ID
    thread_id="9876543210",   # Discord thread ID
    metadata={
        "severity": "critical",
        "service": "api-gateway",
        "alert_source": "prometheus",
    }
)
```

### Record Messages

```python
from nexusops.chatops.db.service import MessageService

message_service = MessageService(session)

message = message_service.add_message(
    message_id="msg-123",
    incident_id="inc-prod-001",
    author="alice",
    platform="discord",
    content="API response time degraded by 2s"
)
```

### Record Approvals

```python
from nexusops.chatops.db.service import ApprovalService

approval_service = ApprovalService(session)

# Record approval
approval = approval_service.record_approval(
    incident_id="inc-prod-001",
    approver_user_id="user-123",
    approver_name="alice",
    approval_type="emoji",
    metadata={"emoji": "✅"}
)

# Record rejection
rejection = approval_service.record_rejection(
    incident_id="inc-prod-001",
    rejector_user_id="user-456",
    rejector_name="bob",
    reason="Need more investigation first"
)
```

### Use Persistent Context Manager

```python
from nexusops.chatops.db.context_manager import PersistentContextManager

context_manager = PersistentContextManager(session)

# Add message
await context_manager.add_message(
    incident_id="inc-prod-001",
    message_id="msg-456",
    author="bot",
    platform="discord",
    content="📊 Investigation complete: API CPU at 85%"
)

# Get thread summary
summary = await context_manager.get_thread_summary("inc-prod-001")
print(summary)  # TL;DR for new members joining thread

# Get all messages
messages = await context_manager.get_thread_messages("inc-prod-001")
for msg in messages:
    print(f"{msg['author']}: {msg['content']}")
```

### Use Persistent Approval Manager

```python
from nexusops.chatops.db.approval_manager import PersistentApprovalManager

approval_manager = PersistentApprovalManager(session)

# Create approval gate
gate = approval_manager.create_gate(
    incident_id="inc-prod-001",
    message_id="msg-789",
    proposal_text="Scale API pods to 10 replicas",
    timeout_seconds=300,
)

# Record emoji reaction
gate.record_emoji_reaction("✅", "user-123", "alice")
# OR
gate.record_text_command("/approve", "user-123", "alice")

# Wait for approval
approved = await gate.wait_for_approval()
if approved:
    print(f"✅ Approved by {gate.approver_name}")
else:
    print(f"❌ Rejected: {gate.rejection_reason}")
```

### Verify Audit Trail

```python
from nexusops.chatops.db.audit import AuditTrail

audit_trail = AuditTrail(session)

# Get incident history
history = audit_trail.get_incident_history("inc-prod-001")
for log in history:
    print(f"{log.timestamp} - {log.action_type}: {log.actor_name}")

# Verify chain integrity
is_valid = audit_trail.verify_chain("inc-prod-001")
print(f"Chain integrity: {'✅ Valid' if is_valid else '❌ Tampered'}")

# Get recent actions
recent = audit_trail.get_recent_actions("inc-prod-001", limit=5)
for log in recent:
    print(f"  {log.action_type}: {log.details}")
```

## Testing

Run Phase 2 tests:

```bash
# Run database tests
pytest tests/chatops/test_database.py -v

# Run all tests (Phase 1 + 2)
pytest tests/chatops/ -v
```

Expected output:
```
tests/chatops/test_database.py::TestAuditTrail::test_record_action PASSED
tests/chatops/test_database.py::TestAuditTrail::test_hash_chain PASSED
tests/chatops/test_database.py::TestIncidentService::test_create_incident PASSED
...
======================== 70+ passed in X.XXs ========================
```

## Production Deployment

### PostgreSQL Setup

For production, use PostgreSQL:

```bash
# Install PostgreSQL driver
pip install asyncpg

# Set DATABASE_URL
export DATABASE_URL="postgresql://nexusops:password@db.example.com:5432/nexusops_chatops"
```

### Database Migrations

For production schema changes, implement Alembic:

```bash
pip install alembic
alembic init -t async migrations
```

### Backup & Recovery

Regular backups:

```bash
# PostgreSQL
pg_dump nexusops_chatops > backup_$(date +%Y%m%d).sql

# Verify chain integrity
python -c "
from nexusops.chatops.db.audit import AuditTrail
audit = AuditTrail(get_session())
for incident in get_active_incidents():
    valid = audit.verify_chain(incident.incident_id)
    print(f'{incident.incident_id}: {\"✅\" if valid else \"❌\"} ')
"
```

## Architecture Benefits

### 1. Immutable Audit Trail

Every action is recorded with:
- **SHA256 hashing**: Cryptographically secure record
- **Chain of custody**: Previous hash links to current record
- **Integrity verification**: Detect any tampering

```
Record 1          Record 2          Record 3
┌─────────┐      ┌─────────┐      ┌─────────┐
│ hash: A │ ←── │ hash: B │ ←── │ hash: C │
│ prev: ∅ │      │ prev: A │      │ prev: B │
└─────────┘      └─────────┘      └─────────┘
```

### 2. Incident Lifecycle Tracking

```
creating ──→ detecting ──→ proposed ──→ approved ──→ executed ──→ resolved ──→ closed
              (analysis)  (proposal)   (human OK)   (automated)   (verified)
```

### 3. Context Persistence

Thread history survives:
- Service restarts
- Network failures
- Crash recovery

New team members can:
- Quickly read incident summary
- Understand investigation progress
- Make informed decisions

### 4. Compliance & Reporting

Complete audit trail enables:
- Post-incident reviews
- Compliance audits (SOC 2, HIPAA, etc.)
- Performance metrics (MTTR, approval time, etc.)

## Next Steps

### Phase 2.1 (Next)
- [ ] Implement PostgreSQL support
- [ ] Add database connection pooling
- [ ] Create database monitoring

### Phase 2.2
- [ ] Implement Alembic migrations
- [ ] Add backup/restore procedures
- [ ] Create data retention policies

### Phase 3
- [ ] Integrate with LangGraph orchestrator
- [ ] Full end-to-end incident response flow
- [ ] Production deployment

## Troubleshooting

### Database Lock Errors (SQLite)

SQLite can have concurrency issues. For production, use PostgreSQL.

For testing SQLite:

```python
# Disable journal mode for faster tests
engine = create_engine(
    "sqlite:///test.db",
    connect_args={"timeout": 30},
    pool_pre_ping=True,
)
```

### Hash Chain Mismatch

If `verify_chain()` returns False:

```python
from nexusops.chatops.db.audit import AuditTrail

audit = AuditTrail(session)
history = audit.get_incident_history("inc-001")

for i, log in enumerate(history):
    print(f"{i}: {log.action_type}")
    print(f"   Hash: {log.record_hash}")
    print(f"   Prev: {log.previous_hash}")
    print()
```

This will help identify where the chain broke.

### Missing Imports

If you get import errors, ensure Phase 2 modules are installed:

```bash
pip install -e ".[chatops]"
python -c "from nexusops.chatops.db import *; print('✅ Imports OK')"
```

## References

- [SQLAlchemy Documentation](https://docs.sqlalchemy.org/)
- [PostgreSQL Documentation](https://www.postgresql.org/docs/)
- [Async Python](https://docs.python.org/3/library/asyncio.html)
- [Hash Chain Wikipedia](https://en.wikipedia.org/wiki/Hash_chain)
- [ACID Properties](https://en.wikipedia.org/wiki/ACID)

---

**Status**: Phase 2 Complete ✅

**Deliverables**:
- ✅ SQLAlchemy ORM models
- ✅ Database configuration & management
- ✅ Immutable audit trail with hash chain
- ✅ Incident, message, and approval services
- ✅ Persistent context manager
- ✅ Persistent approval manager
- ✅ Comprehensive integration tests
- ✅ Production deployment guide

**Ready for**: Phase 3 - LangGraph Orchestration
