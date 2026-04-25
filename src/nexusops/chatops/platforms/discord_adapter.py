"""
Discord (Gateway API) adapter for NexusCommander ChatOps.

Uses discord.py with intents and event handlers for:
- Receiving messages
- Processing emoji reactions
- Sending formatted messages to channels/threads
"""

import asyncio
import logging
from typing import Callable, Optional

try:
    import discord
    from discord.ext import commands
except ImportError:
    raise ImportError(
        "discord.py not installed. Run: pip install 'discord.py>=2.4.0'"
    )

from nexusops.chatops.gateway import ChatGateway, NormalizedMessage, MessageReaction

logger = logging.getLogger(__name__)


class DiscordAdapter(ChatGateway):
    """Discord (Gateway API) implementation of ChatGateway."""

    def __init__(self, token: str, intents: Optional[discord.Intents] = None):
        """
        Args:
            token: Discord bot token
            intents: discord.Intents configuration (default: all intents)
        """
        self.token = token

        # Configure intents
        if intents is None:
            intents = discord.Intents.default()
            intents.message_content = True  # Read message content
            intents.reactions = True  # Read reactions

        # Create bot with intents
        self.bot = commands.Bot(command_prefix="!", intents=intents)

        self._message_handler: Optional[Callable] = None
        self._reaction_handler: Optional[Callable] = None
        self._bot_task: Optional[asyncio.Task] = None

        # Register internal event handlers
        self.bot.add_listener(self._on_ready, "on_ready")
        self.bot.add_listener(self._on_message, "on_message")
        self.bot.add_listener(self._on_reaction_add, "on_reaction_add")

    async def connect(self) -> None:
        """Establish connection to Discord using Gateway API."""
        logger.info("Connecting to Discord...")
        # Start bot in background (don't await - bot.start() is blocking)
        self._bot_task = asyncio.create_task(self.bot.start(self.token))
        # Wait a bit for connection to establish
        await asyncio.sleep(3)

    async def disconnect(self) -> None:
        """Close Discord connection."""
        logger.info("Disconnecting from Discord...")
        await self.bot.close()

    def on_message(self, handler: Callable[[NormalizedMessage], None]) -> None:
        """Register message handler callback."""
        self._message_handler = handler

    def on_reaction(self, handler: Callable[[MessageReaction], None]) -> None:
        """Register reaction handler callback."""
        self._reaction_handler = handler

    async def send_message(
        self,
        channel_id: str,
        content: str,
        thread_id: Optional[str] = None,
    ) -> str:
        """
        Send message to Discord channel or thread.

        Args:
            channel_id: Discord channel ID (numeric string or int)
            content: Message content (supports markdown)
            thread_id: Optional thread ID for threaded messages

        Returns:
            Discord message ID (snowflake)
        """
        try:
            channel_id_int = int(channel_id)
            channel = self.bot.get_channel(channel_id_int)

            if not channel:
                raise ValueError(f"Channel {channel_id} not found")

            # Handle threaded messages
            if thread_id:
                thread_id_int = int(thread_id)
                thread = channel.get_thread(thread_id_int)
                if not thread:
                    raise ValueError(f"Thread {thread_id} not found in {channel_id}")
                message = await thread.send(content)
            else:
                message = await channel.send(content)

            logger.info(f"Sent message {message.id} to channel {channel_id}")
            return str(message.id)

        except Exception as e:
            logger.error(f"Failed to send message to {channel_id}: {e}")
            raise

    async def update_message(
        self,
        message_id: str,
        channel_id: str,
        new_content: str,
    ) -> None:
        """
        Edit existing Discord message.

        Args:
            message_id: Discord message ID
            channel_id: Discord channel ID
            new_content: New message text
        """
        try:
            channel_id_int = int(channel_id)
            message_id_int = int(message_id)

            channel = self.bot.get_channel(channel_id_int)
            if not channel:
                raise ValueError(f"Channel {channel_id} not found")

            message = await channel.fetch_message(message_id_int)
            await message.edit(content=new_content)

            logger.info(f"Updated message {message_id}")

        except Exception as e:
            logger.error(f"Failed to update message {message_id}: {e}")
            raise

    async def add_reaction(
        self,
        message_id: str,
        channel_id: str,
        emoji: str,
    ) -> None:
        """
        Add emoji reaction to message.

        Args:
            message_id: Discord message ID
            channel_id: Discord channel ID
            emoji: Unicode emoji string (e.g., '✅')
        """
        try:
            channel_id_int = int(channel_id)
            message_id_int = int(message_id)

            channel = self.bot.get_channel(channel_id_int)
            if not channel:
                raise ValueError(f"Channel {channel_id} not found")

            message = await channel.fetch_message(message_id_int)
            await message.add_reaction(emoji)

            logger.info(f"Added reaction {emoji} to message {message_id}")

        except Exception as e:
            logger.error(f"Failed to add reaction {emoji} to {message_id}: {e}")
            raise

    async def get_message_history(
        self,
        channel_id: str,
        thread_id: Optional[str] = None,
        limit: int = 50,
    ) -> list[NormalizedMessage]:
        """Fetch message history from channel or thread."""
        try:
            channel_id_int = int(channel_id)
            channel = self.bot.get_channel(channel_id_int)

            if not channel:
                raise ValueError(f"Channel {channel_id} not found")

            # Handle threaded messages
            if thread_id:
                thread_id_int = int(thread_id)
                thread = channel.get_thread(thread_id_int)
                if not thread:
                    raise ValueError(f"Thread {thread_id} not found")
                target = thread
            else:
                target = channel

            messages = []
            async for message in target.history(limit=limit):
                normalized = NormalizedMessage(
                    platform="discord",
                    message_id=str(message.id),
                    thread_id=thread_id or None,
                    author_id=str(message.author.id),
                    author_name=message.author.name,
                    content=message.content,
                    timestamp=message.created_at.timestamp(),
                    channel_id=str(message.channel.id),
                )
                messages.append(normalized)

            # Reverse to get chronological order
            return messages[::-1]

        except Exception as e:
            logger.error(f"Failed to fetch history from {channel_id}: {e}")
            return []

    async def get_channel_info(self, channel_id: str) -> dict:
        """Get metadata about Discord channel."""
        try:
            channel_id_int = int(channel_id)
            channel = self.bot.get_channel(channel_id_int)

            if not channel:
                raise ValueError(f"Channel {channel_id} not found")

            return {
                "name": channel.name,
                "topic": getattr(channel, "topic", None),
                "member_count": len(channel.members) if hasattr(channel, "members") else None,
                "created_at": channel.created_at.isoformat(),
            }

        except Exception as e:
            logger.error(f"Failed to get channel info for {channel_id}: {e}")
            return {}

    async def get_user_info(self, user_id: str) -> dict:
        """Get metadata about Discord user."""
        try:
            user_id_int = int(user_id)
            user = self.bot.get_user(user_id_int)

            if not user:
                # Fallback: fetch from API if not cached
                user = await self.bot.fetch_user(user_id_int)

            return {
                "name": user.name,
                "avatar_url": str(user.avatar.url) if user.avatar else None,
                "status": str(user.status) if hasattr(user, "status") else "unknown",
                "roles": [],  # Roles depend on guild context
            }

        except Exception as e:
            logger.error(f"Failed to get user info for {user_id}: {e}")
            return {}

    # Internal event handlers

    async def _on_ready(self) -> None:
        """Called when bot connects to Discord."""
        logger.info(f"Discord bot ready as {self.bot.user}")

    async def _on_message(self, message: discord.Message) -> None:
        """Handle incoming messages."""
        # Ignore messages from bot itself
        if message.author == self.bot.user:
            return

        # Convert to NormalizedMessage
        normalized = NormalizedMessage(
            platform="discord",
            message_id=str(message.id),
            thread_id=str(message.channel.id) if isinstance(message.channel, discord.Thread) else None,
            author_id=str(message.author.id),
            author_name=message.author.name,
            content=message.content,
            timestamp=message.created_at.timestamp(),
            channel_id=str(message.channel.id),
        )

        # Call registered handler
        if self._message_handler:
            try:
                await self._message_handler(normalized)
            except Exception as e:
                logger.error(f"Error in message handler: {e}", exc_info=True)

    async def _on_reaction_add(
        self,
        reaction: discord.Reaction,
        user: discord.User,
    ) -> None:
        """Handle emoji reactions."""
        # Ignore reactions from bot itself
        if user == self.bot.user:
            return

        # Convert to MessageReaction
        msg_reaction = MessageReaction(
            emoji=str(reaction.emoji),
            user_id=str(user.id),
            user_name=user.name,
            message_id=str(reaction.message.id),
            timestamp=reaction.message.created_at.timestamp(),
        )

        # Call registered handler
        if self._reaction_handler:
            try:
                await self._reaction_handler(msg_reaction)
            except Exception as e:
                logger.error(f"Error in reaction handler: {e}", exc_info=True)
