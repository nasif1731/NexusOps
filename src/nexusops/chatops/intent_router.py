"""
Intent recognition and routing.

Converts natural language user input into structured intents that can
be routed to appropriate handlers (queries, commands, etc.).

Uses lightweight NLP (spacy/regex) initially, can upgrade to local LLM.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class IntentType(str, Enum):
    """Supported user intents."""

    # Queries - read-only information requests
    QUERY_STATUS = "query_status"  # "What's the status?"
    QUERY_HEALTH = "query_health"  # "Is the cluster healthy?"
    QUERY_HISTORY = "query_history"  # "Show me incident history"
    QUERY_INCIDENT = "query_incident"  # "Tell me about incident X"

    # Commands - trigger workflows
    COMMAND_REMEDIATE = "command_remediate"  # "Fix the nginx crash"
    COMMAND_ROLLBACK = "command_rollback"  # "Rollback the config change"
    COMMAND_SCALE = "command_scale"  # "Scale deployment to 3 replicas"
    COMMAND_RESTART = "command_restart"  # "Restart the pod"

    # Admin commands
    COMMAND_APPROVE = "command_approve"  # "/approve"
    COMMAND_REJECT = "command_reject"  # "/reject" or "/deny"
    COMMAND_AUDIT = "command_audit"  # "/audit-log"

    # Unknown/ambiguous
    UNKNOWN = "unknown"


@dataclass
class ParsedIntent:
    """Result of intent parsing."""

    intent_type: IntentType
    confidence: float  # 0.0 - 1.0, how sure are we?
    parameters: dict  # Target resource, action details, etc.
    raw_input: str  # Original user input


class IntentRouter:
    """Parse user input → structured intent."""

    def __init__(self):
        self._query_keywords = {
            "status": ["status", "how is", "what is", "state", "condition"],
            "health": ["health", "healthy", "ok", "alive", "running"],
            "history": ["history", "incidents", "past", "log", "timeline"],
            "incident": ["incident", "about", "incident id", "inc-"],
        }

        self._command_keywords = {
            "remediate": ["fix", "repair", "recover", "resolve"],
            "rollback": ["rollback", "revert", "undo", "roll back"],
            "scale": ["scale", "replicas", "scale up", "scale down"],
            "restart": ["restart", "reboot", "bounce", "cycle"],
        }

        self._admin_keywords = {
            "approve": ["/approve", "approve", "yes", "👍"],
            "reject": ["/reject", "reject", "/deny", "deny", "no", "👎"],
            "audit": ["/audit", "audit-log", "audit log"],
        }

    async def parse(self, user_input: str) -> ParsedIntent:
        """
        Parse user input into structured intent.

        Args:
            user_input: Raw user message

        Returns:
            ParsedIntent with type, confidence, and parameters
        """
        lower = user_input.lower().strip()

        # Check admin commands first (exact matches)
        if "/" in lower:
            intent = self._parse_admin_command(lower)
            if intent:
                return intent

        # Single-word approval/rejection
        if lower in ["approve", "yes", "ok", "👍"]:
            return ParsedIntent(
                intent_type=IntentType.COMMAND_APPROVE,
                confidence=0.95,
                parameters={},
                raw_input=user_input,
            )

        if lower in ["reject", "no", "deny", "👎"]:
            return ParsedIntent(
                intent_type=IntentType.COMMAND_REJECT,
                confidence=0.95,
                parameters={},
                raw_input=user_input,
            )

        # Try query intents
        query_intent = self._parse_query(lower)
        if query_intent:
            return query_intent

        # Try command intents
        command_intent = self._parse_command(lower)
        if command_intent:
            return command_intent

        # Default to unknown
        return ParsedIntent(
            intent_type=IntentType.UNKNOWN,
            confidence=0.0,
            parameters={"reason": "no keywords matched"},
            raw_input=user_input,
        )

    def _parse_admin_command(self, lower: str) -> Optional[ParsedIntent]:
        """Check for admin commands like /approve, /audit-log."""
        if lower.startswith("/approve"):
            return ParsedIntent(
                intent_type=IntentType.COMMAND_APPROVE,
                confidence=0.98,
                parameters={},
                raw_input=lower,
            )

        if lower.startswith("/reject") or lower.startswith("/deny"):
            return ParsedIntent(
                intent_type=IntentType.COMMAND_REJECT,
                confidence=0.98,
                parameters={},
                raw_input=lower,
            )

        if "/audit" in lower:
            # Extract incident ID if provided: /audit inc-123
            parts = lower.split()
            incident_id = None
            if len(parts) > 1:
                incident_id = parts[1]

            return ParsedIntent(
                intent_type=IntentType.COMMAND_AUDIT,
                confidence=0.95,
                parameters={"incident_id": incident_id},
                raw_input=lower,
            )

        return None

    def _parse_query(self, lower: str) -> Optional[ParsedIntent]:
        """Try to match query intents."""
        # Status query
        if any(kw in lower for kw in self._query_keywords["status"]):
            return ParsedIntent(
                intent_type=IntentType.QUERY_STATUS,
                confidence=0.9,
                parameters={"target": self._extract_target(lower)},
                raw_input=lower,
            )

        # Health query
        if any(kw in lower for kw in self._query_keywords["health"]):
            return ParsedIntent(
                intent_type=IntentType.QUERY_HEALTH,
                confidence=0.9,
                parameters={"target": self._extract_target(lower)},
                raw_input=lower,
            )

        # History query
        if any(kw in lower for kw in self._query_keywords["history"]):
            return ParsedIntent(
                intent_type=IntentType.QUERY_HISTORY,
                confidence=0.85,
                parameters={},
                raw_input=lower,
            )

        # Incident query: "tell me about incident inc-123"
        if "incident" in lower and ("inc-" in lower or "id" in lower):
            incident_id = self._extract_incident_id(lower)
            return ParsedIntent(
                intent_type=IntentType.QUERY_INCIDENT,
                confidence=0.85,
                parameters={"incident_id": incident_id},
                raw_input=lower,
            )

        return None

    def _parse_command(self, lower: str) -> Optional[ParsedIntent]:
        """Try to match command intents."""
        # Remediate command
        if any(kw in lower for kw in self._command_keywords["remediate"]):
            return ParsedIntent(
                intent_type=IntentType.COMMAND_REMEDIATE,
                confidence=0.85,
                parameters={"target": self._extract_target(lower)},
                raw_input=lower,
            )

        # Rollback command
        if any(kw in lower for kw in self._command_keywords["rollback"]):
            return ParsedIntent(
                intent_type=IntentType.COMMAND_ROLLBACK,
                confidence=0.85,
                parameters={"target": self._extract_target(lower)},
                raw_input=lower,
            )

        # Scale command
        if any(kw in lower for kw in self._command_keywords["scale"]):
            replicas = self._extract_number(lower)
            return ParsedIntent(
                intent_type=IntentType.COMMAND_SCALE,
                confidence=0.8,
                parameters={
                    "target": self._extract_target(lower),
                    "replicas": replicas,
                },
                raw_input=lower,
            )

        # Restart command
        if any(kw in lower for kw in self._command_keywords["restart"]):
            return ParsedIntent(
                intent_type=IntentType.COMMAND_RESTART,
                confidence=0.85,
                parameters={"target": self._extract_target(lower)},
                raw_input=lower,
            )

        return None

    @staticmethod
    def _extract_target(text: str) -> Optional[str]:
        """Extract resource target from text. E.g., 'nginx' from 'Fix the nginx crash'."""
        # Common deployment names
        common_targets = [
            "nginx",
            "postgres",
            "redis",
            "rabbitmq",
            "mongodb",
            "elasticsearch",
            "kubernetes",
            "k8s",
            "deployment",
            "pod",
            "service",
            "node",
        ]

        for target in common_targets:
            if target in text:
                return target

        # Try to extract capitalized words (likely service names)
        words = text.split()
        for word in words:
            if word and word[0].isupper() and len(word) > 2:
                return word.lower()

        return None

    @staticmethod
    def _extract_number(text: str) -> Optional[int]:
        """Extract numeric value from text. E.g., 3 from 'scale to 3 replicas'."""
        import re

        matches = re.findall(r"\d+", text)
        if matches:
            return int(matches[0])
        return None

    @staticmethod
    def _extract_incident_id(text: str) -> Optional[str]:
        """Extract incident ID. E.g., 'inc-12345' from text."""
        import re

        match = re.search(r"inc-\d+", text)
        if match:
            return match.group(0)
        return None
