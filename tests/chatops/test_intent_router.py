"""
Tests for intent_router module.

Tests NLP-style parsing of user input into structured intents.
"""

import pytest
from nexusops.chatops.intent_router import IntentRouter, IntentType


@pytest.fixture
def router():
    """Provide an IntentRouter instance."""
    return IntentRouter()


class TestQueryIntents:
    """Test parsing of query/read-only intents."""

    @pytest.mark.asyncio
    async def test_status_query_simple(self, router):
        """Test simple status query."""
        intent = await router.parse("What's the status?")
        assert intent.intent_type == IntentType.QUERY_STATUS
        assert intent.confidence >= 0.85

    @pytest.mark.asyncio
    async def test_status_query_with_target(self, router):
        """Test status query with specific target."""
        intent = await router.parse("What's the status of nginx?")
        assert intent.intent_type == IntentType.QUERY_STATUS
        assert intent.parameters.get("target") == "nginx"

    @pytest.mark.asyncio
    async def test_health_query(self, router):
        """Test cluster health query."""
        intent = await router.parse("Is the cluster healthy?")
        assert intent.intent_type == IntentType.QUERY_HEALTH
        assert intent.confidence >= 0.85

    @pytest.mark.asyncio
    async def test_history_query(self, router):
        """Test incident history query."""
        intent = await router.parse("Show me incident history")
        assert intent.intent_type == IntentType.QUERY_HISTORY
        assert intent.confidence >= 0.80

    @pytest.mark.asyncio
    async def test_incident_query(self, router):
        """Test query for specific incident."""
        intent = await router.parse("Tell me about incident inc-12345")
        assert intent.intent_type == IntentType.QUERY_INCIDENT
        assert intent.parameters.get("incident_id") == "inc-12345"


class TestCommandIntents:
    """Test parsing of command intents."""

    @pytest.mark.asyncio
    async def test_remediate_command(self, router):
        """Test remediation command."""
        intent = await router.parse("Fix the nginx crash")
        assert intent.intent_type == IntentType.COMMAND_REMEDIATE
        assert intent.parameters.get("target") == "nginx"

    @pytest.mark.asyncio
    async def test_rollback_command(self, router):
        """Test rollback command."""
        intent = await router.parse("Rollback the config change")
        assert intent.intent_type == IntentType.COMMAND_ROLLBACK

    @pytest.mark.asyncio
    async def test_scale_command_with_number(self, router):
        """Test scale command with replica count."""
        intent = await router.parse("Scale nginx to 3 replicas")
        assert intent.intent_type == IntentType.COMMAND_SCALE
        assert intent.parameters.get("target") == "nginx"
        assert intent.parameters.get("replicas") == 3

    @pytest.mark.asyncio
    async def test_restart_command(self, router):
        """Test restart command."""
        intent = await router.parse("Restart the pod")
        assert intent.intent_type == IntentType.COMMAND_RESTART


class TestAdminIntents:
    """Test parsing of admin/approval commands."""

    @pytest.mark.asyncio
    async def test_approve_command(self, router):
        """Test approval command."""
        intent = await router.parse("/approve")
        assert intent.intent_type == IntentType.COMMAND_APPROVE
        assert intent.confidence > 0.95

    @pytest.mark.asyncio
    async def test_approve_single_word(self, router):
        """Test single-word approval."""
        intent = await router.parse("approve")
        assert intent.intent_type == IntentType.COMMAND_APPROVE

    @pytest.mark.asyncio
    async def test_reject_command(self, router):
        """Test rejection command."""
        intent = await router.parse("/reject")
        assert intent.intent_type == IntentType.COMMAND_REJECT
        assert intent.confidence > 0.95

    @pytest.mark.asyncio
    async def test_deny_command(self, router):
        """Test deny alias."""
        intent = await router.parse("/deny")
        assert intent.intent_type == IntentType.COMMAND_REJECT

    @pytest.mark.asyncio
    async def test_audit_log_command(self, router):
        """Test audit log command."""
        intent = await router.parse("/audit inc-12345")
        assert intent.intent_type == IntentType.COMMAND_AUDIT
        assert intent.parameters.get("incident_id") == "inc-12345"


class TestEdgeCases:
    """Test edge cases and error handling."""

    @pytest.mark.asyncio
    async def test_unknown_input(self, router):
        """Test unknown input."""
        intent = await router.parse("xyzabc gibberish")
        assert intent.intent_type == IntentType.UNKNOWN
        assert intent.confidence == 0.0

    @pytest.mark.asyncio
    async def test_mixed_case(self, router):
        """Test case-insensitive parsing."""
        intent = await router.parse("FIX the NGINX crash")
        assert intent.intent_type == IntentType.COMMAND_REMEDIATE

    @pytest.mark.asyncio
    async def test_extra_whitespace(self, router):
        """Test handling of extra whitespace."""
        intent = await router.parse("  /approve  \n")
        assert intent.intent_type == IntentType.COMMAND_APPROVE

    @pytest.mark.asyncio
    async def test_emoji_approval(self, router):
        """Test emoji approval."""
        intent = await router.parse("👍")
        assert intent.intent_type == IntentType.COMMAND_APPROVE

    @pytest.mark.asyncio
    async def test_emoji_rejection(self, router):
        """Test emoji rejection."""
        intent = await router.parse("👎")
        assert intent.intent_type == IntentType.COMMAND_REJECT
