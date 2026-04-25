"""
NexusCommander ChatOps Layer

Bidirectional chat interface (Discord/Slack) for human-in-the-loop incident response.

Exports:
- ChatGateway: Abstract interface for chat platforms
- NormalizedMessage: Platform-agnostic message format
- IntentRouter: Command/query parsing
- ApprovalManager: Emoji reaction & command approval gates
- ContextManager: Thread history & persistence
"""

from .gateway import ChatGateway, NormalizedMessage, MessageReaction
from .intent_router import IntentRouter, IntentType, ParsedIntent
from .normalizer import MessageNormalizer
from .formatter import MessageFormatter
from .approval_manager import ApprovalGate, ApprovalManager
from .context_manager import ContextManager

__all__ = [
    "ChatGateway",
    "NormalizedMessage",
    "MessageReaction",
    "IntentRouter",
    "IntentType",
    "ParsedIntent",
    "MessageNormalizer",
    "MessageFormatter",
    "ApprovalGate",
    "ApprovalManager",
    "ContextManager",
]
