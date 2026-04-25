"""
Slack (Socket Mode) adapter for NexusCommander ChatOps.

Uses slack_sdk with Socket Mode for:
- Receiving messages and reactions
- Sending formatted messages to channels/threads
- Managing conversations

Note: Socket Mode requires SLACK_APP_TOKEN (xapp-1-...) in addition to SLACK_BOT_TOKEN.
"""

import asyncio
import logging
from typing import Callable, Optional

logger = logging.getLogger(__name__)


class SlackAdapter:
    """
    Slack (Socket Mode) implementation of ChatGateway.

    NOT YET IMPLEMENTED - placeholder for Phase 2.

    Will use slack_sdk with Socket Mode for async event handling.
    Similar interface to DiscordAdapter.
    """

    def __init__(self, bot_token: str, app_token: str):
        """
        Args:
            bot_token: SLACK_BOT_TOKEN (xoxb-...)
            app_token: SLACK_APP_TOKEN (xapp-...)
        """
        raise NotImplementedError(
            "SlackAdapter coming in Phase 2. "
            "For now, use DiscordAdapter for ChatOps."
        )
