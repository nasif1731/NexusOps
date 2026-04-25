"""
SQLAlchemy ORM models for ChatOps persistence.

Phase 2: Create database tables for:
- Incidents
- Thread messages
- Approvals
- Audit logs

Supports PostgreSQL and SQLite.
"""

from datetime import datetime
from sqlalchemy import Column, String, DateTime, Integer, JSON, Boolean, ForeignKey, create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()


class Incident(Base):
    """Represents a single incident with its status and metadata."""

    __tablename__ = "incidents"

    incident_id = Column(String(36), primary_key=True)
    channel_id = Column(String(255), nullable=False)
    thread_id = Column(String(255), nullable=True)
    status = Column(
        String(50),
        default="detecting",
        nullable=False,
    )
    # Status values: detecting, proposed, approved, rejected, executed, resolved, closed
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    incident_metadata = Column(JSON, default={})

    # Relationships
    messages = relationship("ThreadMessage", back_populates="incident", cascade="all, delete-orphan")
    approvals = relationship("Approval", back_populates="incident", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Incident {self.incident_id} [{self.status}]>"


class ThreadMessage(Base):
    """A single message in an incident thread."""

    __tablename__ = "thread_messages"

    message_id = Column(String(255), primary_key=True)
    incident_id = Column(String(36), ForeignKey("incidents.incident_id"), nullable=False)
    author = Column(String(100), nullable=False)  # 'bot' | user name
    platform = Column(String(50), nullable=False)  # 'discord' | 'slack'
    content = Column(String(4096), nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    reaction_count = Column(Integer, default=0)

    # Relationships
    incident = relationship("Incident", back_populates="messages")

    def __repr__(self):
        return f"<ThreadMessage {self.message_id} from {self.author}>"


class Approval(Base):
    """Record of a user approval (emoji or command)."""

    __tablename__ = "approvals"

    approval_id = Column(String(36), primary_key=True)
    incident_id = Column(String(36), ForeignKey("incidents.incident_id"), nullable=False)
    approver_user_id = Column(String(255), nullable=False)
    approver_name = Column(String(100), nullable=False)
    approval_type = Column(String(50), nullable=False)  # 'emoji' | 'command' | 'timeout'
    approved_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    audit_hash = Column(String(64), nullable=True)  # SHA256 of previous record
    approval_metadata = Column(JSON, default={})  # {emoji: '✅'} | {command: '/approve'}

    # Relationships
    incident = relationship("Incident", back_populates="approvals")

    def __repr__(self):
        return f"<Approval {self.approval_id} by {self.approver_name}>"


class AuditLog(Base):
    """Immutable audit trail with SHA256 hash chain."""

    __tablename__ = "audit_logs"

    audit_id = Column(String(36), primary_key=True)
    incident_id = Column(String(36), nullable=False, index=True)
    action_type = Column(String(50), nullable=False)
    # 'proposal' | 'approval' | 'execution' | 'rejection' | 'timeout'
    actor = Column(String(255), nullable=False)  # user_id or 'bot'
    actor_name = Column(String(100), nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    details = Column(JSON, nullable=False)
    previous_hash = Column(String(64), nullable=True)  # For hash chain
    record_hash = Column(String(64), nullable=False, unique=True)

    def __repr__(self):
        return f"<AuditLog {self.audit_id} {self.action_type}>"


def create_db_engine(database_url: str):
    """Create SQLAlchemy engine from database URL.

    Args:
        database_url: Database URL
            - PostgreSQL: postgresql://user:pass@localhost/dbname
            - SQLite: sqlite:///nexusops.db

    Returns:
        SQLAlchemy Engine
    """
    engine = create_engine(
        database_url,
        echo=False,  # Set to True for SQL logging
    )
    return engine


def init_db(engine):
    """Create all tables in database."""
    Base.metadata.create_all(engine)


def drop_all_tables(engine):
    """Drop all tables (use with caution!)."""
    Base.metadata.drop_all(engine)
