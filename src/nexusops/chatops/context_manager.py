"""
Thread history and context management for ChatOps.

Stores conversation history in database and provides context injection
for new channel members joining ongoing incidents.

Uses SQLAlchemy ORM with PostgreSQL/SQLite support.
"""

import logging
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)


class ContextManager:
    """
    Manage incident thread history and context.

    Phase 2: Database integration.
    For now: in-memory storage of recent messages.
    """

    def __init__(self):
        """Initialize context manager."""
        self._incident_messages: dict[str, list[dict]] = {}

    async def add_message(
        self,
        incident_id: str,
        author: str,
        content: str,
        timestamp: Optional[float] = None,
        platform: str = "unknown",
    ) -> None:
        """
        Record message in incident thread.

        Args:
            incident_id: Unique incident ID
            author: Message author (bot or user name)
            content: Message text
            timestamp: Unix timestamp (defaults to now)
            platform: Chat platform (discord, slack, etc.)
        """
        if incident_id not in self._incident_messages:
            self._incident_messages[incident_id] = []

        if timestamp is None:
            timestamp = datetime.utcnow().timestamp()

        self._incident_messages[incident_id].append({
            "author": author,
            "content": content,
            "timestamp": timestamp,
            "platform": platform,
        })

        logger.debug(f"Recorded message in incident {incident_id}")

    async def get_thread_summary(
        self,
        incident_id: str,
        max_messages: int = 10,
    ) -> str:
        """
        Generate TL;DR summary of incident thread.

        Used for context injection when new members join.

        Args:
            incident_id: Incident to summarize
            max_messages: Max messages to include in summary

        Returns:
            Formatted TL;DR string
        """
        messages = self._incident_messages.get(incident_id, [])

        if not messages:
            return f"No thread history for {incident_id}"

        # Get last N messages
        recent = messages[-max_messages:]

        summary = f"📌 **Incident Thread Summary: {incident_id}**\n\n"
        summary += "**Timeline:**\n"

        for msg in recent:
            author = msg["author"]
            content_preview = msg["content"][:80].replace("\n", " ")
            summary += f"  • **{author}**: {content_preview}\n"

        return summary

    async def get_thread_messages(
        self,
        incident_id: str,
    ) -> list[dict]:
        """
        Get all messages in incident thread.

        Returns:
            List of message dicts with author, content, timestamp
        """
        return self._incident_messages.get(incident_id, [])

    async def clear_incident_context(self, incident_id: str) -> None:
        """Clear thread history for completed incident."""
        self._incident_messages.pop(incident_id, None)
        logger.debug(f"Cleared context for {incident_id}")

    def get_active_incidents(self) -> list[str]:
        """Get list of incidents with active thread history."""
        return list(self._incident_messages.keys())
