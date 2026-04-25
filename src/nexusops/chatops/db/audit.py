"""Immutable audit trail with SHA256 hash chain."""

import hashlib
import json
import uuid
from datetime import datetime
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from nexusops.chatops.db.models import AuditLog


def compute_hash(content: str) -> str:
    """Compute SHA256 hash of content."""
    return hashlib.sha256(content.encode()).hexdigest()


def compute_record_hash(
    incident_id: str,
    action_type: str,
    actor: str,
    timestamp: str,
    details: Dict[str, Any],
    previous_hash: Optional[str] = None,
) -> str:
    """
    Compute SHA256 hash for audit record.
    
    Includes previous hash for chain of custody.
    """
    content = json.dumps(
        {
            "incident_id": incident_id,
            "action_type": action_type,
            "actor": actor,
            "timestamp": timestamp,
            "details": details,
            "previous_hash": previous_hash or "",
        },
        sort_keys=True,
    )
    return compute_hash(content)


class AuditTrail:
    """Manages immutable audit logs with hash chain."""

    def __init__(self, session: Session):
        """
        Initialize audit trail.
        
        Args:
            session: SQLAlchemy session for database operations
        """
        self.session = session

    def get_last_hash(self, incident_id: str) -> Optional[str]:
        """Get the hash of the most recent audit log for an incident."""
        last_log = (
            self.session.query(AuditLog)
            .filter_by(incident_id=incident_id)
            .order_by(AuditLog.timestamp.desc())
            .first()
        )
        return last_log.record_hash if last_log else None

    def record_action(
        self,
        incident_id: str,
        action_type: str,
        actor: str,
        actor_name: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> AuditLog:
        """
        Record an action in the immutable audit trail.
        
        Args:
            incident_id: The incident ID
            action_type: Type of action (proposal, approval, execution, rejection, timeout)
            actor: User ID or 'bot'
            actor_name: Human-readable name of actor
            details: Additional details as dict
            
        Returns:
            Created AuditLog record
            
        Raises:
            ValueError: If hash chain is broken
        """
        audit_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat()
        details = details or {}
        
        # Get previous hash
        previous_hash = self.get_last_hash(incident_id)
        
        # Compute record hash
        record_hash = compute_record_hash(
            incident_id=incident_id,
            action_type=action_type,
            actor=actor,
            timestamp=timestamp,
            details=details,
            previous_hash=previous_hash,
        )
        
        # Create audit log record
        log = AuditLog(
            audit_id=audit_id,
            incident_id=incident_id,
            action_type=action_type,
            actor=actor,
            actor_name=actor_name,
            timestamp=datetime.fromisoformat(timestamp),
            details=details,
            previous_hash=previous_hash,
            record_hash=record_hash,
        )
        
        self.session.add(log)
        self.session.commit()
        
        return log

    def verify_chain(self, incident_id: str) -> bool:
        """
        Verify the hash chain integrity for an incident.
        
        Returns:
            True if all hashes are valid, False otherwise
        """
        logs = (
            self.session.query(AuditLog)
            .filter_by(incident_id=incident_id)
            .order_by(AuditLog.timestamp.asc())
            .all()
        )
        
        previous_hash = None
        for log in logs:
            # Recompute hash
            expected_hash = compute_record_hash(
                incident_id=log.incident_id,
                action_type=log.action_type,
                actor=log.actor,
                timestamp=log.timestamp.isoformat(),
                details=log.details,
                previous_hash=log.previous_hash,
            )
            
            # Verify hash matches
            if log.record_hash != expected_hash:
                return False
            
            # Verify chain link
            if log.previous_hash != previous_hash:
                return False
            
            previous_hash = log.record_hash
        
        return True

    def get_incident_history(self, incident_id: str) -> list[AuditLog]:
        """Get all audit logs for an incident in chronological order."""
        return (
            self.session.query(AuditLog)
            .filter_by(incident_id=incident_id)
            .order_by(AuditLog.timestamp.asc())
            .all()
        )

    def get_recent_actions(self, incident_id: str, limit: int = 10) -> list[AuditLog]:
        """Get recent actions for an incident."""
        return (
            self.session.query(AuditLog)
            .filter_by(incident_id=incident_id)
            .order_by(AuditLog.timestamp.desc())
            .limit(limit)
            .all()
        )
