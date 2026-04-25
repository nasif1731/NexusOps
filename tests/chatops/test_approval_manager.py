"""
Tests for approval_manager module.

Tests approval gate creation, emoji reactions, text commands, timeouts.
"""

import asyncio
import pytest
from nexusops.chatops.approval_manager import ApprovalGate, ApprovalManager


class TestApprovalGate:
    """Test individual approval gate behavior."""

    def test_create_approval_gate(self):
        """Test approval gate creation."""
        gate = ApprovalGate(
            incident_id="inc-123",
            message_id="msg-456",
            proposal_text="Scale to 1 replica",
        )
        assert gate.incident_id == "inc-123"
        assert not gate.approved
        assert not gate.rejected

    def test_record_emoji_approval(self):
        """Test recording emoji approval (✅)."""
        gate = ApprovalGate(
            incident_id="inc-123",
            message_id="msg-456",
            proposal_text="Scale",
        )
        result = gate.record_emoji_reaction("✅", "user-789", "alice")
        assert result is True
        assert gate.approved
        assert gate.approver_id == "user-789"
        assert gate.approver_name == "alice"

    def test_record_emoji_rejection(self):
        """Test recording emoji rejection (❌)."""
        gate = ApprovalGate(
            incident_id="inc-123",
            message_id="msg-456",
            proposal_text="Scale",
        )
        result = gate.record_emoji_reaction("❌", "user-789", "alice")
        assert result is True
        assert gate.rejected
        assert not gate.approved

    def test_reject_unrecognized_emoji(self):
        """Test that unrecognized emojis are ignored."""
        gate = ApprovalGate(
            incident_id="inc-123",
            message_id="msg-456",
            proposal_text="Scale",
        )
        result = gate.record_emoji_reaction("👍", "user-789", "alice")
        assert result is False
        assert not gate.approved
        assert not gate.rejected

    def test_record_text_command_approve(self):
        """Test /approve text command."""
        gate = ApprovalGate(
            incident_id="inc-123",
            message_id="msg-456",
            proposal_text="Scale",
        )
        result = gate.record_text_command("/approve", "user-789", "alice")
        assert result is True
        assert gate.approved

    def test_record_text_command_reject_with_reason(self):
        """Test /reject with optional reason."""
        gate = ApprovalGate(
            incident_id="inc-123",
            message_id="msg-456",
            proposal_text="Scale",
        )
        result = gate.record_text_command(
            "/reject Too risky",
            "user-789",
            "alice",
        )
        assert result is True
        assert gate.rejected
        assert "Too risky" in gate.rejection_reason

    def test_double_approval_prevented(self):
        """Test that approving twice is prevented."""
        gate = ApprovalGate(
            incident_id="inc-123",
            message_id="msg-456",
            proposal_text="Scale",
        )
        assert gate.record_emoji_reaction("✅", "user-1", "alice") is True
        assert gate.record_emoji_reaction("✅", "user-2", "bob") is False

    def test_approval_after_rejection_prevented(self):
        """Test that approving after rejection is prevented."""
        gate = ApprovalGate(
            incident_id="inc-123",
            message_id="msg-456",
            proposal_text="Scale",
        )
        assert gate.record_emoji_reaction("❌", "user-1", "alice") is True
        assert gate.record_emoji_reaction("✅", "user-2", "bob") is False

    @pytest.mark.asyncio
    async def test_wait_for_approval_success(self):
        """Test waiting for approval via emoji."""
        gate = ApprovalGate(
            incident_id="inc-123",
            message_id="msg-456",
            proposal_text="Scale",
            timeout_seconds=5,
        )

        async def approve_after_delay():
            await asyncio.sleep(0.1)
            gate.record_emoji_reaction("✅", "user-789", "alice")

        # Run approval task in parallel
        approve_task = asyncio.create_task(approve_after_delay())
        result = await gate.wait_for_approval()
        await approve_task

        assert result is True

    @pytest.mark.asyncio
    async def test_wait_for_approval_timeout(self):
        """Test approval timeout."""
        gate = ApprovalGate(
            incident_id="inc-123",
            message_id="msg-456",
            proposal_text="Scale",
            timeout_seconds=0.2,  # Very short timeout
        )

        result = await gate.wait_for_approval()
        assert result is False
        assert gate.rejected
        assert gate.rejection_reason == "Approval timeout"

    def test_time_remaining(self):
        """Test time remaining calculation."""
        gate = ApprovalGate(
            incident_id="inc-123",
            message_id="msg-456",
            proposal_text="Scale",
            timeout_seconds=100,
        )
        gate._start_time = asyncio.get_event_loop().time()
        remaining = gate.time_remaining()
        assert 0 < remaining <= 100

    def test_gate_serialization(self):
        """Test serializing gate to dict."""
        gate = ApprovalGate(
            incident_id="inc-123",
            message_id="msg-456",
            proposal_text="Scale",
        )
        gate.record_emoji_reaction("✅", "user-789", "alice")

        data = gate.to_dict()
        assert data["incident_id"] == "inc-123"
        assert data["approved"] is True
        assert data["approver_id"] == "user-789"


class TestApprovalManager:
    """Test centralized approval manager."""

    def test_create_approval_gate(self):
        """Test creating gate via manager."""
        manager = ApprovalManager()
        gate = manager.create_gate(
            incident_id="inc-123",
            message_id="msg-456",
            proposal_text="Scale",
        )
        assert gate is not None
        assert gate.incident_id == "inc-123"

    def test_get_gate(self):
        """Test retrieving gate."""
        manager = ApprovalManager()
        created_gate = manager.create_gate(
            incident_id="inc-123",
            message_id="msg-456",
            proposal_text="Scale",
        )
        retrieved_gate = manager.get_gate("inc-123")
        assert retrieved_gate is created_gate

    def test_get_nonexistent_gate(self):
        """Test getting non-existent gate."""
        manager = ApprovalManager()
        gate = manager.get_gate("nonexistent")
        assert gate is None

    def test_process_emoji_reaction(self):
        """Test manager routes emoji reactions correctly."""
        manager = ApprovalManager()
        manager.create_gate(
            incident_id="inc-123",
            message_id="msg-456",
            proposal_text="Scale",
        )

        result = manager.process_emoji_reaction(
            incident_id="inc-123",
            emoji="✅",
            user_id="user-789",
            user_name="alice",
        )
        assert result is True

        gate = manager.get_gate("inc-123")
        assert gate.approved

    def test_process_text_command(self):
        """Test manager routes text commands correctly."""
        manager = ApprovalManager()
        manager.create_gate(
            incident_id="inc-123",
            message_id="msg-456",
            proposal_text="Scale",
        )

        result = manager.process_text_command(
            incident_id="inc-123",
            command="/approve",
            user_id="user-789",
            user_name="alice",
        )
        assert result is True

    def test_cleanup_gate(self):
        """Test removing completed gate."""
        manager = ApprovalManager()
        manager.create_gate(
            incident_id="inc-123",
            message_id="msg-456",
            proposal_text="Scale",
        )
        assert manager.get_gate("inc-123") is not None

        manager.cleanup_gate("inc-123")
        assert manager.get_gate("inc-123") is None

    def test_get_active_gates(self):
        """Test listing active gates."""
        manager = ApprovalManager()
        manager.create_gate("inc-1", "msg-1", "proposal-1")
        manager.create_gate("inc-2", "msg-2", "proposal-2")

        active = manager.get_active_gates()
        assert len(active) == 2
        assert "inc-1" in active
        assert "inc-2" in active

    def test_get_gate_status(self):
        """Test getting gate status."""
        manager = ApprovalManager()
        gate = manager.create_gate(
            incident_id="inc-123",
            message_id="msg-456",
            proposal_text="Scale",
        )
        gate.record_emoji_reaction("✅", "user-789", "alice")

        status = manager.get_gate_status("inc-123")
        assert status is not None
        assert status["approved"] is True
        assert status["approver_name"] == "alice"

    def test_nonexistent_gate_status(self):
        """Test getting status of non-existent gate."""
        manager = ApprovalManager()
        status = manager.get_gate_status("nonexistent")
        assert status is None
