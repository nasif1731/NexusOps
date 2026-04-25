"""
Database layer for ChatOps persistence.

Phase 2: Implement SQLAlchemy models and database operations.
"""

from nexusops.chatops.db.models import (
    Incident,
    ThreadMessage,
    Approval,
    AuditLog,
    Base,
    create_db_engine,
    init_db,
    drop_all_tables,
)
from nexusops.chatops.db.config import (
    DatabaseConfig,
    DatabaseManager,
    get_db_manager,
    get_session,
)
from nexusops.chatops.db.audit import AuditTrail, compute_hash, compute_record_hash
from nexusops.chatops.db.service import (
    IncidentService,
    MessageService,
    ApprovalService,
)

__all__ = [
    # Models
    "Incident",
    "ThreadMessage",
    "Approval",
    "AuditLog",
    "Base",
    "create_db_engine",
    "init_db",
    "drop_all_tables",
    # Config
    "DatabaseConfig",
    "DatabaseManager",
    "get_db_manager",
    "get_session",
    # Audit
    "AuditTrail",
    "compute_hash",
    "compute_record_hash",
    # Services
    "IncidentService",
    "MessageService",
    "ApprovalService",
]
