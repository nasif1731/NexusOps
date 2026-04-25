"""
Message normalization: convert platform-specific → NexusState.

Adapts chat messages to the LangGraph execution model.
"""

import uuid
from datetime import datetime

from nexusops.chatops.gateway import NormalizedMessage
from nexusops.graph.state import NexusState


class MessageNormalizer:
    """Convert platform messages to NexusOps state."""

    @staticmethod
    def message_to_incident_trigger(
        msg: NormalizedMessage,
    ) -> dict:
        """Convert chat message to incident trigger dict."""
        return {
            "type": "chat_trigger",
            "channel_id": msg.channel_id,
            "thread_id": msg.thread_id,
            "user_id": msg.author_id,
            "user_name": msg.author_name,
            "content": msg.content,
            "timestamp": msg.timestamp,
            "platform": msg.platform,
            "message_id": msg.message_id,
        }

    @staticmethod
    def normalize_to_nexus_state(
        msg: NormalizedMessage,
        incident_id: str,
    ) -> NexusState:
        """Create initial NexusState from chat message."""
        return NexusState(
            incident_id=incident_id,
            telemetry_event={
                "type": "chat_command",
                "platform": msg.platform,
                "user": msg.author_name,
                "command": msg.content,
                "channel": msg.channel_id,
            },
            infrastructure_logs=[],
            audit_trail=[
                {
                    "timestamp": datetime.utcfromtimestamp(msg.timestamp).isoformat(),
                    "step": "chat_trigger",
                    "actor": msg.author_id,
                    "actor_name": msg.author_name,
                    "platform": msg.platform,
                    "message_id": msg.message_id,
                }
            ],
        )

    @staticmethod
    def create_incident_id() -> str:
        """Generate incident ID in format 'inc-{uuid}'."""
        short_uuid = str(uuid.uuid4()).split("-")[0]
        return f"inc-{short_uuid}"
