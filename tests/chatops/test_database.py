"""Integration tests for database layer."""

import pytest
import tempfile
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from nexusops.chatops.db.models import Base, Incident, ThreadMessage, Approval, AuditLog
from nexusops.chatops.db.config import DatabaseManager, DatabaseConfig
from nexusops.chatops.db.audit import AuditTrail, compute_hash, compute_record_hash
from nexusops.chatops.db.service import IncidentService, MessageService, ApprovalService
from nexusops.chatops.db.context_manager import PersistentContextManager
from nexusops.chatops.db.approval_manager import PersistentApprovalGate, PersistentApprovalManager


@pytest.fixture
def temp_db():
    """Create a temporary SQLite database for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        db_url = f"sqlite:///{db_path}"
        
        # Create engine and init database
        engine = create_engine(db_url, connect_args={"check_same_thread": False})
        Base.metadata.create_all(engine)
        
        SessionFactory = sessionmaker(bind=engine)
        yield SessionFactory, engine
        
        # Cleanup
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture
def session(temp_db):
    """Create a database session for testing."""
    SessionFactory, _ = temp_db
    session = SessionFactory()
    yield session
    session.close()


# Test Audit Trail
class TestAuditTrail:
    """Test immutable audit trail with hash chain."""

    def test_record_action(self, session):
        """Test recording an action."""
        audit_trail = AuditTrail(session)
        
        log = audit_trail.record_action(
            incident_id="inc-001",
            action_type="proposal",
            actor="bot",
            actor_name="NexusCommander",
            details={"target": "nginx", "action": "restart"},
        )
        
        assert log.incident_id == "inc-001"
        assert log.action_type == "proposal"
        assert log.record_hash is not None
        assert len(log.record_hash) == 64  # SHA256 hex is 64 chars

    def test_hash_chain(self, session):
        """Test that hash chain links correctly."""
        audit_trail = AuditTrail(session)
        
        # Record first action
        log1 = audit_trail.record_action(
            incident_id="inc-001",
            action_type="proposal",
            actor="bot",
            actor_name="NexusCommander",
        )
        
        # Record second action
        log2 = audit_trail.record_action(
            incident_id="inc-001",
            action_type="approval",
            actor="user-123",
            actor_name="alice",
        )
        
        # Verify chain
        assert log2.previous_hash == log1.record_hash
        assert log1.previous_hash is None

    def test_verify_chain_integrity(self, session):
        """Test chain integrity verification."""
        audit_trail = AuditTrail(session)
        
        # Create chain
        audit_trail.record_action("inc-001", "proposal", "bot")
        audit_trail.record_action("inc-001", "approval", "user-123", "alice")
        audit_trail.record_action("inc-001", "execution", "bot")
        
        # Verify chain is intact
        assert audit_trail.verify_chain("inc-001") is True

    def test_hash_computation(self):
        """Test hash computation."""
        hash1 = compute_record_hash(
            incident_id="inc-001",
            action_type="proposal",
            actor="bot",
            timestamp="2026-04-24T10:00:00",
            details={"target": "nginx"},
        )
        
        # Same inputs should produce same hash
        hash2 = compute_record_hash(
            incident_id="inc-001",
            action_type="proposal",
            actor="bot",
            timestamp="2026-04-24T10:00:00",
            details={"target": "nginx"},
        )
        
        assert hash1 == hash2
        assert len(hash1) == 64


# Test Incident Service
class TestIncidentService:
    """Test incident service."""

    def test_create_incident(self, session):
        """Test creating an incident."""
        service = IncidentService(session)
        
        incident = service.create_incident(
            incident_id="inc-001",
            channel_id="ch-123",
            thread_id="th-456",
        )
        
        assert incident.incident_id == "inc-001"
        assert incident.status == "detecting"
        assert incident.channel_id == "ch-123"

    def test_get_incident(self, session):
        """Test retrieving an incident."""
        service = IncidentService(session)
        
        created = service.create_incident(
            incident_id="inc-001",
            channel_id="ch-123",
        )
        
        retrieved = service.get_incident("inc-001")
        assert retrieved.incident_id == created.incident_id

    def test_update_status(self, session):
        """Test updating incident status."""
        service = IncidentService(session)
        
        service.create_incident("inc-001", "ch-123")
        updated = service.update_incident_status("inc-001", "proposed")
        
        assert updated.status == "proposed"

    def test_list_active_incidents(self, session):
        """Test listing active incidents."""
        service = IncidentService(session)
        
        service.create_incident("inc-001", "ch-123")
        service.create_incident("inc-002", "ch-456")
        service.update_incident_status("inc-002", "closed")
        
        active = service.list_active_incidents()
        assert len(active) == 1
        assert active[0].incident_id == "inc-001"


# Test Message Service
class TestMessageService:
    """Test message service."""

    def test_add_message(self, session):
        """Test adding a message."""
        service = MessageService(session)
        
        msg = service.add_message(
            message_id="msg-123",
            incident_id="inc-001",
            author="alice",
            platform="discord",
            content="Looking into nginx crash",
        )
        
        assert msg.message_id == "msg-123"
        assert msg.author == "alice"

    def test_get_incident_messages(self, session):
        """Test retrieving incident messages."""
        service = MessageService(session)
        
        service.add_message("msg-1", "inc-001", "alice", "discord", "Message 1")
        service.add_message("msg-2", "inc-001", "bot", "discord", "Message 2")
        service.add_message("msg-3", "inc-001", "alice", "discord", "Message 3")
        
        messages = service.get_incident_messages("inc-001")
        assert len(messages) == 3

    def test_increment_reaction_count(self, session):
        """Test incrementing reaction count."""
        service = MessageService(session)
        
        service.add_message("msg-1", "inc-001", "alice", "discord", "Test")
        
        msg = service.increment_reaction_count("msg-1")
        assert msg.reaction_count == 1
        
        msg = service.increment_reaction_count("msg-1")
        assert msg.reaction_count == 2


# Test Approval Service
class TestApprovalService:
    """Test approval service."""

    def test_record_approval(self, session):
        """Test recording an approval."""
        service = ApprovalService(session)
        
        approval = service.record_approval(
            incident_id="inc-001",
            approver_user_id="user-123",
            approver_name="alice",
            approval_type="emoji",
            metadata={"emoji": "✅"},
        )
        
        assert approval.approval_type == "emoji"
        assert approval.approver_name == "alice"

    def test_has_approval(self, session):
        """Test checking for approval."""
        service = ApprovalService(session)
        
        assert service.has_approval("inc-001") is False
        
        service.record_approval("inc-001", "user-123", "alice", "emoji")
        assert service.has_approval("inc-001") is True

    def test_has_rejection(self, session):
        """Test checking for rejection."""
        service = ApprovalService(session)
        
        assert service.has_rejection("inc-001") is False
        
        service.record_rejection("inc-001", "user-123", "alice", "Not ready")
        assert service.has_rejection("inc-001") is True


# Test Persistent Context Manager
class TestPersistentContextManager:
    """Test persistent context manager."""

    @pytest.mark.asyncio
    async def test_add_message(self, session):
        """Test adding a message."""
        manager = PersistentContextManager(session)
        
        result = await manager.add_message(
            incident_id="inc-001",
            message_id="msg-123",
            author="alice",
            platform="discord",
            content="Investigating issue",
        )
        
        assert result["message_id"] == "msg-123"
        assert result["author"] == "alice"

    @pytest.mark.asyncio
    async def test_get_thread_messages(self, session):
        """Test retrieving thread messages."""
        manager = PersistentContextManager(session)
        
        await manager.add_message("inc-001", "msg-1", "alice", "discord", "Message 1")
        await manager.add_message("inc-001", "msg-2", "bot", "discord", "Message 2")
        
        messages = await manager.get_thread_messages("inc-001")
        assert len(messages) == 2

    @pytest.mark.asyncio
    async def test_get_thread_summary(self, session):
        """Test generating thread summary."""
        manager = PersistentContextManager(session)
        
        await manager.add_message("inc-001", "msg-1", "alice", "discord", "Found issue")
        await manager.add_message("inc-001", "msg-2", "bot", "discord", "Proposing fix")
        
        summary = await manager.get_thread_summary("inc-001")
        assert "inc-001" in summary
        assert "2 messages" in summary


# Test Persistent Approval Manager
class TestPersistentApprovalManager:
    """Test persistent approval manager."""

    def test_create_gate(self, session):
        """Test creating approval gate."""
        manager = PersistentApprovalManager(session)
        
        gate = manager.create_gate(
            incident_id="inc-001",
            message_id="msg-123",
            proposal_text="Scale to 5 replicas",
        )
        
        assert gate.incident_id == "inc-001"
        assert gate.approved is False

    def test_record_emoji_approval(self, session):
        """Test recording emoji approval."""
        manager = PersistentApprovalManager(session)
        
        gate = manager.create_gate("inc-001", "msg-123", "Restart service")
        result = gate.record_emoji_reaction("✅", "user-123", "alice")
        
        assert result is True
        assert gate.approved is True
        assert gate.approver_name == "alice"

    def test_record_text_command(self, session):
        """Test recording text command approval."""
        manager = PersistentApprovalManager(session)
        
        gate = manager.create_gate("inc-001", "msg-123", "Proposal")
        result = gate.record_text_command("/approve", "user-123", "alice")
        
        assert result is True
        assert gate.approved is True

    def test_get_active_gates(self, session):
        """Test listing active gates."""
        manager = PersistentApprovalManager(session)
        
        manager.create_gate("inc-001", "msg-1", "Proposal 1")
        manager.create_gate("inc-002", "msg-2", "Proposal 2")
        
        active = manager.get_active_gates()
        assert len(active) == 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
