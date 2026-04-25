"""
Abstract gateway interface for chat platforms.

Defines platform-agnostic message types and callback handlers.
Implementations: DiscordAdapter, SlackAdapter
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Callable, Optional
from datetime import datetime


@dataclass
class NormalizedMessage:
    """Platform-agnostic message format."""

    platform: str  # 'discord' | 'slack'
    message_id: str  # platform-specific ID
    thread_id: Optional[str]  # thread/conversation ID
    author_id: str  # platform user ID
    author_name: str  # user's display name
    content: str  # message text
    timestamp: float  # Unix timestamp
    channel_id: str  # platform channel/conversation ID


@dataclass
class MessageReaction:
    """User reaction to a message (emoji, etc.)."""

    emoji: str
    user_id: str
    user_name: str
    message_id: str
    timestamp: float


class ChatGateway(ABC):
    """Abstract interface for bidirectional chat platforms."""

    @abstractmethod
    async def connect(self) -> None:
        """
        Establish persistent connection to chat platform.
        Should run indefinitely until disconnect() is called.
        """
        pass

    @abstractmethod
    async def disconnect(self) -> None:
        """Close connection to chat platform."""
        pass

    @abstractmethod
    def on_message(self, handler: Callable[[NormalizedMessage], None]) -> None:
        """
        Register callback for incoming messages.

        Args:
            handler: Async function that receives NormalizedMessage
        """
        pass

    @abstractmethod
    def on_reaction(self, handler: Callable[[MessageReaction], None]) -> None:
        """
        Register callback for emoji reactions.

        Args:
            handler: Async function that receives MessageReaction
        """
        pass

    @abstractmethod
    async def send_message(
        self,
        channel_id: str,
        content: str,
        thread_id: Optional[str] = None,
    ) -> str:
        """
        Send message to chat platform.

        Args:
            channel_id: Platform channel ID
            content: Message text (supports markdown)
            thread_id: Optional thread ID (for threaded conversations)

        Returns:
            Platform message ID for later reference
        """
        pass

    @abstractmethod
    async def update_message(
        self,
        message_id: str,
        channel_id: str,
        new_content: str,
    ) -> None:
        """
        Edit existing message.

        Args:
            message_id: Platform message ID to update
            channel_id: Channel containing message
            new_content: New message text
        """
        pass

    @abstractmethod
    async def add_reaction(
        self,
        message_id: str,
        channel_id: str,
        emoji: str,
    ) -> None:
        """
        Add emoji reaction to message.

        Args:
            message_id: Platform message ID
            channel_id: Channel containing message
            emoji: Unicode emoji string (e.g., '✅', '❌')
        """
        pass

    @abstractmethod
    async def get_message_history(
        self,
        channel_id: str,
        thread_id: Optional[str] = None,
        limit: int = 50,
    ) -> list[NormalizedMessage]:
        """
        Fetch message history from channel/thread.

        Args:
            channel_id: Platform channel ID
            thread_id: Optional thread ID for threaded messages
            limit: Max messages to fetch

        Returns:
            List of NormalizedMessage objects
        """
        pass

    @abstractmethod
    async def get_channel_info(self, channel_id: str) -> dict:
        """
        Get metadata about channel.

        Returns:
            Dict with keys: name, topic, member_count, created_at
        """
        pass

    @abstractmethod
    async def get_user_info(self, user_id: str) -> dict:
        """
        Get metadata about user.

        Returns:
            Dict with keys: name, avatar_url, status, roles
        """
        pass
