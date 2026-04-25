"""
Approval gate and manager for human-in-the-loop remediation.

Handles emoji reactions (✅, ❌) and text commands (/approve, /reject)
to approve or reject proposed remediation actions.
"""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Optional, Callable


class ApprovalGate:
    """
    Wait for human approval on a remediation proposal.

    Supports:
    - Emoji reactions: ✅ (approve), ❌ (reject)
    - Text commands: /approve, /reject
    - Timeout: auto-reject after timeout_seconds
    """

    def __init__(
        self,
        incident_id: str,
        message_id: str,
        proposal_text: str,
        timeout_seconds: int = 300,
        on_approved: Optional[Callable] = None,
        on_rejected: Optional[Callable] = None,
    ):
        """
        Args:
            incident_id: Unique incident identifier
            message_id: Chat platform message ID containing proposal
            proposal_text: The proposal text sent to user
            timeout_seconds: Seconds to wait for approval (default 5 min)
            on_approved: Callback when approved (user_id, approver_name)
            on_rejected: Callback when rejected (user_id, rejector_name, reason)
        """
        self.incident_id = incident_id
        self.message_id = message_id
        self.proposal_text = proposal_text
        self.timeout_seconds = timeout_seconds

        self.approved = False
        self.rejected = False
        self.approver_id: Optional[str] = None
        self.approver_name: Optional[str] = None
        self.approval_time: Optional[datetime] = None
        self.rejection_reason: Optional[str] = None

        self._start_time: Optional[float] = None
        self._approval_event = asyncio.Event()

    async def wait_for_approval(self) -> bool:
        """
        Block until approval/rejection or timeout.

        Returns:
            True if approved, False if rejected/timeout
        """
        self._start_time = asyncio.get_event_loop().time()

        try:
            # Wait for approval signal or timeout
            await asyncio.wait_for(
                self._approval_event.wait(),
                timeout=self.timeout_seconds,
            )
        except asyncio.TimeoutError:
            self.rejected = True
            self.rejection_reason = "Approval timeout"
            return False

        return self.approved

    def record_emoji_reaction(
        self,
        emoji: str,
        user_id: str,
        user_name: str,
    ) -> bool:
        """
        Record emoji reaction on proposal message.

        Args:
            emoji: Unicode emoji (✅ or ❌)
            user_id: Platform user ID
            user_name: User's display name

        Returns:
            True if reaction was processed, False if unexpected emoji
        """
        if emoji == "✅":
            return self._record_approval(user_id, user_name, "emoji")
        elif emoji == "❌":
            return self._record_rejection(user_id, user_name, "User rejected proposal")
        else:
            return False

    def record_text_command(
        self,
        command: str,
        user_id: str,
        user_name: str,
    ) -> bool:
        """
        Record text command approval/rejection.

        Args:
            command: Text command like '/approve' or '/reject'
            user_id: Platform user ID
            user_name: User's display name

        Returns:
            True if command was processed, False if unrecognized
        """
        lower_cmd = command.lower().strip()

        if lower_cmd.startswith("/approve"):
            return self._record_approval(user_id, user_name, "command")
        elif lower_cmd.startswith("/reject") or lower_cmd.startswith("/deny"):
            # Extract optional reason: /reject reason here
            reason = "User rejected proposal"
            if len(command) > len("/reject"):
                reason = command[len("/reject") :].strip()
            return self._record_rejection(user_id, user_name, reason)
        else:
            return False

    def _record_approval(
        self,
        user_id: str,
        user_name: str,
        method: str,
    ) -> bool:
        """Internal: record approval."""
        if self.approved or self.rejected:
            return False  # Already decided

        self.approved = True
        self.approver_id = user_id
        self.approver_name = user_name
        from datetime import datetime, UTC
        self.approval_time = datetime.now(UTC)
        self._approval_event.set()

        return True

    def _record_rejection(
        self,
        user_id: str,
        user_name: str,
        reason: str,
    ) -> bool:
        """Internal: record rejection."""
        if self.approved or self.rejected:
            return False  # Already decided

        self.rejected = True
        self.approver_id = user_id
        self.approver_name = user_name
        self.rejection_reason = reason
        self._approval_event.set()

        return True

    def is_expired(self) -> bool:
        """Check if approval window has expired."""
        if self._start_time is None:
            return False

        elapsed = asyncio.get_event_loop().time() - self._start_time
        return elapsed > self.timeout_seconds

    def time_remaining(self) -> int:
        """Return seconds remaining before timeout."""
        if self._start_time is None:
            return self.timeout_seconds

        elapsed = asyncio.get_event_loop().time() - self._start_time
        remaining = self.timeout_seconds - elapsed

        return max(0, int(remaining))

    def to_dict(self) -> dict:
        """Serialize approval gate state."""
        return {
            "incident_id": self.incident_id,
            "message_id": self.message_id,
            "approved": self.approved,
            "rejected": self.rejected,
            "approver_id": self.approver_id,
            "approver_name": self.approver_name,
            "approval_time": self.approval_time.isoformat() if self.approval_time else None,
            "rejection_reason": self.rejection_reason,
            "time_remaining": self.time_remaining(),
        }


class ApprovalManager:
    """
    Centralized manager for active approval gates.

    Tracks multiple concurrent approval gates (one per incident)
    and routes reactions/commands to appropriate gates.
    """

    def __init__(self):
        self._gates: dict[str, ApprovalGate] = {}  # incident_id → ApprovalGate

    def create_gate(
        self,
        incident_id: str,
        message_id: str,
        proposal_text: str,
        timeout_seconds: int = 300,
    ) -> ApprovalGate:
        """
        Create new approval gate for incident.

        Args:
            incident_id: Unique incident identifier
            message_id: Chat message ID containing proposal
            proposal_text: Proposal text
            timeout_seconds: Approval timeout

        Returns:
            ApprovalGate instance
        """
        gate = ApprovalGate(
            incident_id=incident_id,
            message_id=message_id,
            proposal_text=proposal_text,
            timeout_seconds=timeout_seconds,
        )

        self._gates[incident_id] = gate
        return gate

    def get_gate(self, incident_id: str) -> Optional[ApprovalGate]:
        """Get active approval gate for incident."""
        return self._gates.get(incident_id)

    def process_emoji_reaction(
        self,
        incident_id: str,
        emoji: str,
        user_id: str,
        user_name: str,
    ) -> bool:
        """
        Route emoji reaction to appropriate gate.

        Returns:
            True if processed, False if no active gate
        """
        gate = self.get_gate(incident_id)
        if not gate:
            return False

        return gate.record_emoji_reaction(emoji, user_id, user_name)

    def process_text_command(
        self,
        incident_id: str,
        command: str,
        user_id: str,
        user_name: str,
    ) -> bool:
        """
        Route text command to appropriate gate.

        Returns:
            True if processed, False if no active gate
        """
        gate = self.get_gate(incident_id)
        if not gate:
            return False

        return gate.record_text_command(command, user_id, user_name)

    def cleanup_gate(self, incident_id: str) -> None:
        """Remove completed approval gate."""
        self._gates.pop(incident_id, None)

    def cleanup_expired_gates(self) -> list[str]:
        """Remove all expired gates, return their incident IDs."""
        expired = [
            incident_id
            for incident_id, gate in self._gates.items()
            if gate.is_expired()
        ]

        for incident_id in expired:
            self.cleanup_gate(incident_id)

        return expired

    def get_active_gates(self) -> list[str]:
        """Get list of active approval gate incident IDs."""
        return list(self._gates.keys())

    def get_gate_status(self, incident_id: str) -> Optional[dict]:
        """Get gate status for monitoring/debugging."""
        gate = self.get_gate(incident_id)
        if not gate:
            return None

        return gate.to_dict()
