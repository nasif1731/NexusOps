"""Database-backed context manager for incident threads."""

from datetime import datetime
from typing import Optional, List
from sqlalchemy.orm import Session

from nexusops.chatops.db.service import MessageService


class PersistentContextManager:
    """Stores and retrieves incident thread history from database."""

    def __init__(self, session: Session):
        """
        Initialize context manager with database session.
        
        Args:
            session: SQLAlchemy session for database operations
        """
        self.session = session
        self.message_service = MessageService(session)

    async def add_message(
        self,
        incident_id: str,
        message_id: str,
        author: str,
        platform: str,
        content: str,
    ) -> dict:
        """
        Record message in incident thread.
        
        Args:
            incident_id: The incident ID
            message_id: The message ID
            author: Author name or 'bot'
            platform: 'discord' or 'slack'
            content: Message content
            
        Returns:
            Dict with message details
        """
        msg = self.message_service.add_message(
            message_id=message_id,
            incident_id=incident_id,
            author=author,
            platform=platform,
            content=content,
        )
        
        return {
            "message_id": msg.message_id,
            "incident_id": msg.incident_id,
            "author": msg.author,
            "content": msg.content[:100],
            "timestamp": msg.timestamp.isoformat(),
        }

    async def get_thread_messages(
        self,
        incident_id: str,
        limit: int = 100,
    ) -> List[dict]:
        """
        Fetch all messages for an incident.
        
        Args:
            incident_id: The incident ID
            limit: Maximum number of messages to retrieve
            
        Returns:
            List of message dicts
        """
        messages = self.message_service.get_incident_messages(incident_id, limit)
        return [
            {
                "message_id": m.message_id,
                "author": m.author,
                "platform": m.platform,
                "content": m.content,
                "timestamp": m.timestamp.isoformat(),
                "reactions": m.reaction_count,
            }
            for m in messages
        ]

    async def get_thread_summary(self, incident_id: str) -> str:
        """
        Generate TL;DR summary of incident thread for new members.
        
        Args:
            incident_id: The incident ID
            
        Returns:
            Markdown formatted summary
        """
        messages = self.message_service.get_incident_messages(incident_id, limit=20)
        
        if not messages:
            return f"**Incident {incident_id}**\n\nNo messages yet."
        
        # Build summary
        lines = [f"**Incident Summary: {incident_id}**\n"]
        
        # Add recent messages
        lines.append("**Recent Messages:**")
        for msg in messages[-5:]:  # Last 5 messages
            author_label = "🤖" if msg.author == "bot" else "👤"
            lines.append(f"{author_label} **{msg.author}**: {msg.content[:80]}...")
        
        # Add engagement metrics
        total_messages = len(messages)
        reactions = sum(m.reaction_count for m in messages)
        lines.append(f"\n**Activity**: {total_messages} messages, {reactions} reactions")
        
        return "\n".join(lines)

    async def clear_incident_context(self, incident_id: str) -> bool:
        """
        Archive/clear context for a completed incident.
        
        Note: Data remains in database but marked as archived.
        
        Args:
            incident_id: The incident ID
            
        Returns:
            True if successful
        """
        # In a real implementation, mark messages as archived
        # For now, just return True (data persists in DB)
        return True

    async def get_active_incidents(self) -> List[str]:
        """
        Get list of incidents with active threads.
        
        Returns:
            List of incident IDs with recent activity
        """
        from nexusops.chatops.db.models import Incident
        
        # Get incidents with recent messages (last 24 hours)
        from datetime import timedelta
        cutoff = datetime.utcnow() - timedelta(hours=24)
        
        active = self.session.query(Incident).filter(
            Incident.updated_at >= cutoff,
            Incident.status.in_(["detecting", "proposed", "approved", "executed"]),
        ).all()
        
        return [inc.incident_id for inc in active]

    def increment_reaction(self, message_id: str) -> bool:
        """
        Increment reaction count for a message.
        
        Args:
            message_id: The message ID
            
        Returns:
            True if successful
        """
        msg = self.message_service.increment_reaction_count(message_id)
        return msg is not None
