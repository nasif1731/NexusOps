"""Database service layer for ChatOps entities."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from nexusops.chatops.db.models import Incident, ThreadMessage, Approval
from nexusops.chatops.db.audit import AuditTrail


class IncidentService:
    """Service for managing incidents."""

    def __init__(self, session: Session):
        """Initialize incident service."""
        self.session = session
        self.audit_trail = AuditTrail(session)

    def create_incident(
        self,
        incident_id: str,
        channel_id: str,
        thread_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Incident:
        """Create a new incident."""
        incident = Incident(
            incident_id=incident_id,
            channel_id=channel_id,
            thread_id=thread_id,
            status="detecting",
            incident_metadata=metadata or {},
        )
        self.session.add(incident)
        self.session.commit()
        
        # Record in audit trail
        self.audit_trail.record_action(
            incident_id=incident_id,
            action_type="created",
            actor="system",
            actor_name="NexusCommander",
            details={"channel_id": channel_id, "thread_id": thread_id},
        )
        
        return incident

    def get_incident(self, incident_id: str) -> Optional[Incident]:
        """Get incident by ID."""
        return self.session.query(Incident).filter_by(incident_id=incident_id).first()

    def update_incident_status(self, incident_id: str, status: str) -> Incident:
        """Update incident status."""
        incident = self.get_incident(incident_id)
        if not incident:
            raise ValueError(f"Incident {incident_id} not found")
        
        old_status = incident.status
        incident.status = status
        incident.updated_at = datetime.utcnow()
        self.session.commit()
        
        # Record in audit trail
        self.audit_trail.record_action(
            incident_id=incident_id,
            action_type="status_changed",
            actor="system",
            actor_name="NexusCommander",
            details={"old_status": old_status, "new_status": status},
        )
        
        return incident

    def list_active_incidents(self) -> List[Incident]:
        """Get all active incidents."""
        statuses = ["detecting", "proposed", "approved", "executed"]
        return self.session.query(Incident).filter(Incident.status.in_(statuses)).all()

    def close_incident(self, incident_id: str) -> Incident:
        """Mark incident as closed."""
        return self.update_incident_status(incident_id, "closed")


class MessageService:
    """Service for managing thread messages."""

    def __init__(self, session: Session):
        """Initialize message service."""
        self.session = session

    def add_message(
        self,
        message_id: str,
        incident_id: str,
        author: str,
        platform: str,
        content: str,
    ) -> ThreadMessage:
        """Add a message to an incident thread."""
        message = ThreadMessage(
            message_id=message_id,
            incident_id=incident_id,
            author=author,
            platform=platform,
            content=content,
            timestamp=datetime.utcnow(),
        )
        self.session.add(message)
        self.session.commit()
        return message

    def get_message(self, message_id: str) -> Optional[ThreadMessage]:
        """Get message by ID."""
        return self.session.query(ThreadMessage).filter_by(message_id=message_id).first()

    def get_incident_messages(self, incident_id: str, limit: int = 100) -> List[ThreadMessage]:
        """Get all messages for an incident."""
        return (
            self.session.query(ThreadMessage)
            .filter_by(incident_id=incident_id)
            .order_by(ThreadMessage.timestamp.asc())
            .limit(limit)
            .all()
        )

    def increment_reaction_count(self, message_id: str) -> Optional[ThreadMessage]:
        """Increment reaction count for a message."""
        message = self.get_message(message_id)
        if message:
            message.reaction_count += 1
            self.session.commit()
        return message


class ApprovalService:
    """Service for managing approvals."""

    def __init__(self, session: Session):
        """Initialize approval service."""
        self.session = session
        self.audit_trail = AuditTrail(session)

    def record_approval(
        self,
        incident_id: str,
        approver_user_id: str,
        approver_name: str,
        approval_type: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Approval:
        """Record an approval."""
        approval_id = str(uuid.uuid4())
        approval = Approval(
            approval_id=approval_id,
            incident_id=incident_id,
            approver_user_id=approver_user_id,
            approver_name=approver_name,
            approval_type=approval_type,
            approved_at=datetime.utcnow(),
            approval_metadata=metadata or {},
        )
        self.session.add(approval)
        self.session.commit()
        
        # Record in audit trail
        self.audit_trail.record_action(
            incident_id=incident_id,
            action_type="approval",
            actor=approver_user_id,
            actor_name=approver_name,
            details={
                "approval_type": approval_type,
                "approval_id": approval_id,
                **(metadata or {}),
            },
        )
        
        return approval

    def record_rejection(
        self,
        incident_id: str,
        rejector_user_id: str,
        rejector_name: str,
        reason: str = None,
    ) -> Approval:
        """Record a rejection."""
        approval_id = str(uuid.uuid4())
        approval = Approval(
            approval_id=approval_id,
            incident_id=incident_id,
            approver_user_id=rejector_user_id,
            approver_name=rejector_name,
            approval_type="rejection",
            approved_at=datetime.utcnow(),
            approval_metadata={"reason": reason} if reason else {},
        )
        self.session.add(approval)
        self.session.commit()
        
        # Record in audit trail
        self.audit_trail.record_action(
            incident_id=incident_id,
            action_type="rejection",
            actor=rejector_user_id,
            actor_name=rejector_name,
            details={"reason": reason},
        )
        
        return approval

    def get_incident_approvals(self, incident_id: str) -> List[Approval]:
        """Get all approvals for an incident."""
        return (
            self.session.query(Approval)
            .filter_by(incident_id=incident_id)
            .order_by(Approval.approved_at.desc())
            .all()
        )

    def has_approval(self, incident_id: str) -> bool:
        """Check if incident has been approved (any approval type except rejection/timeout)."""
        approval = (
            self.session.query(Approval)
            .filter_by(incident_id=incident_id)
            .filter(Approval.approval_type.in_(["emoji", "command", "approval"]))
            .first()
        )
        return approval is not None

    def has_rejection(self, incident_id: str) -> bool:
        """Check if incident has been rejected."""
        rejection = (
            self.session.query(Approval)
            .filter_by(incident_id=incident_id, approval_type="rejection")
            .first()
        )
        return rejection is not None
