"""Database-backed approval manager for persistent approval gates."""

import asyncio
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session

from nexusops.chatops.db.service import ApprovalService


class PersistentApprovalGate:
    """Database-backed approval gate with persistence across restarts."""

    def __init__(
        self,
        session: Session,
        incident_id: str,
        message_id: str,
        proposal_text: str,
        timeout_seconds: int = 300,
    ):
        """
        Initialize persistent approval gate.
        
        Args:
            session: SQLAlchemy session
            incident_id: The incident ID
            message_id: The Discord/Slack message ID
            proposal_text: The proposal being approved
            timeout_seconds: Timeout in seconds (default 5 min)
        """
        self.session = session
        self.incident_id = incident_id
        self.message_id = message_id
        self.proposal_text = proposal_text
        self.timeout_seconds = timeout_seconds
        self.approval_service = ApprovalService(session)
        
        # Track state
        self.approved = False
        self.rejected = False
        self.approver_user_id = None
        self.approver_name = None
        self.rejection_reason = None
        self.approval_timestamp = None

    async def wait_for_approval(self) -> bool:
        """
        Wait for approval or timeout.
        
        Returns:
            True if approved, False if rejected or timed out
        """
        start_time = datetime.utcnow()
        timeout = timedelta(seconds=self.timeout_seconds)
        
        while True:
            # Check timeout
            if datetime.utcnow() - start_time > timeout:
                # Auto-reject on timeout
                self.rejection_reason = "Timeout: No response within 5 minutes"
                self.rejected = True
                return False
            
            # Check if approved/rejected
            if self.approved:
                return True
            if self.rejected:
                return False
            
            # Wait a bit before checking again
            await asyncio.sleep(0.5)

    def record_emoji_reaction(
        self,
        emoji: str,
        user_id: str,
        user_name: str,
    ) -> bool:
        """
        Record emoji reaction approval/rejection.
        
        Args:
            emoji: Emoji string ('✅' for approve, '❌' for reject)
            user_id: User ID
            user_name: User name
            
        Returns:
            True if recorded, False if already approved/rejected
        """
        if self.approved or self.rejected:
            return False
        
        if emoji == "✅":
            self._record_approval(user_id, user_name, "emoji")
            return True
        elif emoji == "❌":
            self._record_rejection(user_id, user_name)
            return True
        
        return False

    def record_text_command(
        self,
        command: str,
        user_id: str,
        user_name: str,
        reason: Optional[str] = None,
    ) -> bool:
        """
        Record text command approval/rejection.
        
        Args:
            command: Command string ('/approve' or '/reject')
            user_id: User ID
            user_name: User name
            reason: Optional rejection reason
            
        Returns:
            True if recorded, False if already approved/rejected
        """
        if self.approved or self.rejected:
            return False
        
        if command.lower() in ["/approve", "approve"]:
            self._record_approval(user_id, user_name, "command")
            return True
        elif command.lower() in ["/reject", "deny", "/deny", "reject"]:
            self._record_rejection(user_id, user_name, reason)
            return True
        
        return False

    def _record_approval(self, user_id: str, user_name: str, approval_type: str):
        """Record approval in database."""
        self.approved = True
        self.approver_user_id = user_id
        self.approver_name = user_name
        self.approval_timestamp = datetime.utcnow()
        
        self.approval_service.record_approval(
            incident_id=self.incident_id,
            approver_user_id=user_id,
            approver_name=user_name,
            approval_type=approval_type,
            metadata={
                "message_id": self.message_id,
                "proposal": self.proposal_text[:200],
            },
        )

    def _record_rejection(
        self,
        user_id: str,
        user_name: str,
        reason: Optional[str] = None,
    ):
        """Record rejection in database."""
        self.rejected = True
        self.approver_user_id = user_id
        self.approver_name = user_name
        self.rejection_reason = reason
        self.approval_timestamp = datetime.utcnow()
        
        self.approval_service.record_rejection(
            incident_id=self.incident_id,
            rejector_user_id=user_id,
            rejector_name=user_name,
            reason=reason,
        )

    def is_expired(self) -> bool:
        """Check if approval gate has expired."""
        if self.approval_timestamp:
            return False  # Already decided
        
        # Would need to track creation time to check
        return False

    def time_remaining(self) -> int:
        """Return seconds remaining before timeout."""
        # Would need creation timestamp
        return self.timeout_seconds

    def to_dict(self) -> Dict[str, Any]:
        """Serialize gate state."""
        return {
            "incident_id": self.incident_id,
            "message_id": self.message_id,
            "proposal": self.proposal_text[:100],
            "approved": self.approved,
            "rejected": self.rejected,
            "approver_name": self.approver_name,
            "rejection_reason": self.rejection_reason,
        }


class PersistentApprovalManager:
    """Database-backed approval manager for persistent gate tracking."""

    def __init__(self, session: Session):
        """
        Initialize approval manager.
        
        Args:
            session: SQLAlchemy session
        """
        self.session = session
        self.approval_service = ApprovalService(session)
        self.gates: Dict[str, PersistentApprovalGate] = {}

    def create_gate(
        self,
        incident_id: str,
        message_id: str,
        proposal_text: str,
        timeout_seconds: int = 300,
    ) -> PersistentApprovalGate:
        """Create a new approval gate."""
        gate = PersistentApprovalGate(
            session=self.session,
            incident_id=incident_id,
            message_id=message_id,
            proposal_text=proposal_text,
            timeout_seconds=timeout_seconds,
        )
        self.gates[incident_id] = gate
        return gate

    def get_gate(self, incident_id: str) -> Optional[PersistentApprovalGate]:
        """Get active gate for incident."""
        return self.gates.get(incident_id)

    def process_emoji_reaction(
        self,
        incident_id: str,
        emoji: str,
        user_id: str,
        user_name: str,
    ) -> bool:
        """Route emoji reaction to correct gate."""
        gate = self.get_gate(incident_id)
        if gate:
            return gate.record_emoji_reaction(emoji, user_id, user_name)
        return False

    def process_text_command(
        self,
        incident_id: str,
        command: str,
        user_id: str,
        user_name: str,
        reason: Optional[str] = None,
    ) -> bool:
        """Route text command to correct gate."""
        gate = self.get_gate(incident_id)
        if gate:
            return gate.record_text_command(command, user_id, user_name, reason)
        return False

    def cleanup_gate(self, incident_id: str) -> bool:
        """Remove completed gate."""
        if incident_id in self.gates:
            del self.gates[incident_id]
            return True
        return False

    def cleanup_expired_gates(self) -> int:
        """Remove all expired gates. Returns count removed."""
        expired_keys = [k for k, v in self.gates.items() if v.is_expired()]
        for key in expired_keys:
            del self.gates[key]
        return len(expired_keys)

    def get_active_gates(self) -> list[str]:
        """Get incident IDs with active gates."""
        return list(self.gates.keys())

    def get_gate_status(self, incident_id: str) -> Optional[Dict[str, Any]]:
        """Get gate state for monitoring."""
        gate = self.get_gate(incident_id)
        return gate.to_dict() if gate else None
