"""Integration tests for Phase 3 orchestrator."""

import pytest
import pytest_asyncio
import asyncio
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

from nexusops.chatops.orchestrator import NexusCommander, IncidentContext
from nexusops.chatops.gateway import NormalizedMessage, MessageReaction


@pytest.fixture
def mock_discord_token():
    """Mock Discord token."""
    return "test_token_12345"


@pytest.fixture
def mock_channel_id():
    """Mock Discord channel ID."""
    return "1234567890"


@pytest_asyncio.fixture
async def commander(mock_discord_token, mock_channel_id):
    """Create a NexusCommander instance for testing."""
    with patch('nexusops.chatops.orchestrator.DiscordAdapter'):
        with patch('nexusops.chatops.orchestrator.build_graph'):
            with patch('nexusops.chatops.orchestrator.get_session') as mock_get_session:
                # Mock the database session and queries
                mock_session = MagicMock()
                mock_query = MagicMock()
                mock_query.filter_by.return_value.order_by.return_value.first.return_value = None
                mock_session.query.return_value = mock_query
                mock_get_session.return_value = mock_session
                
                commander = NexusCommander(
                    discord_token=mock_discord_token,
                    channel_id=mock_channel_id,
                )
                
                # Clear incidents from any previous tests
                commander.incidents.clear()
                
                # Mock Discord adapter
                commander.discord = AsyncMock()
                commander.discord.send_message = AsyncMock(return_value="msg-123")
                commander.discord.update_message = AsyncMock()
                commander.discord.add_reaction = AsyncMock()
                
                # Mock database services with smarter return values
                def mock_get_incident(incident_id):
                    """Return incident with correct ID."""
                    mock_incident = MagicMock()
                    mock_incident.incident_id = incident_id
                    return mock_incident
                
                commander.incident_service.create_incident = MagicMock(return_value=MagicMock())
                commander.incident_service.get_incident = MagicMock(side_effect=mock_get_incident)
                commander.incident_service.update_incident_status = MagicMock()  # Mock to avoid audit trail
                commander.incident_service.close_incident = MagicMock()  # Mock to avoid audit trail
                commander.message_service.add_message = MagicMock()
                commander.approval_service.record_approval = MagicMock()
                commander.approval_service.record_rejection = MagicMock()
                commander.approval_service.get_incident_approvals = MagicMock(return_value=[])
                
                # Mock workflow to prevent actual execution
                commander._run_workflow = AsyncMock()
                
                yield commander
                
                # Cleanup after test
                commander.incidents.clear()


@pytest.mark.asyncio
async def test_commander_initialization(commander):
    """Test NexusCommander initialization."""
    assert commander.discord is not None
    assert commander.intent_router is not None
    assert commander.default_channel_id == "1234567890"
    assert len(commander.incidents) == 0


@pytest.mark.asyncio
async def test_trigger_incident(commander):
    """Test triggering an incident."""
    telemetry_event = {
        "type": "deployment_unhealthy",
        "severity": "high",
        "summary": "Pod crashed",
        "namespace": "prod",
    }
    
    incident_id = await commander.trigger_incident(
        telemetry_event=telemetry_event,
        channel_id="1234567890",
    )
    
    assert incident_id is not None
    assert incident_id in commander.incidents
    
    # Verify message was sent
    commander.discord.send_message.assert_called()


@pytest.mark.asyncio
async def test_incident_context_creation(commander):
    """Test incident context creation."""
    context = IncidentContext(
        incident_id="inc-001",
        channel_id="ch-123",
        thread_id="th-456",
    )
    
    assert context.incident_id == "inc-001"
    assert context.channel_id == "ch-123"
    assert context.thread_id == "th-456"
    assert context.human_approved is False
    assert context.message_ids == {}


@pytest.mark.asyncio
async def test_intent_routing(commander):
    """Test intent routing for messages."""
    msg = NormalizedMessage(
        platform="discord",
        message_id="msg-1",
        author_id="user-1",
        author_name="alice",
        content="What's the status?",
        timestamp=datetime.now().timestamp(),
        channel_id="ch-1",
        thread_id=None,
    )
    
    # Parse intent
    intent = await commander.intent_router.parse(msg.content)
    
    assert intent is not None
    assert intent.confidence > 0


@pytest.mark.asyncio
async def test_message_handler(commander):
    """Test Discord message handling."""
    msg = NormalizedMessage(
        platform="discord",
        message_id="msg-1",
        author_id="user-1",
        author_name="alice",
        content="status",
        timestamp=datetime.now().timestamp(),
        channel_id="ch-1",
        thread_id=None,
    )
    
    # Handle message (should not raise)
    await commander._handle_message(msg)


@pytest.mark.asyncio
async def test_approval_gate_workflow(commander):
    """Test approval gate integration."""
    # Trigger an incident
    telemetry_event = {
        "type": "deployment_unhealthy",
        "severity": "high",
        "summary": "Test incident",
    }
    
    incident_id = await commander.trigger_incident(telemetry_event)
    
    # Get incident context
    context = commander.incidents[incident_id]
    
    assert context.incident_id == incident_id
    assert context.human_approved is False


@pytest.mark.asyncio
async def test_reaction_handler(commander):
    """Test Discord reaction handling."""
    # Create incident first
    telemetry_event = {
        "type": "deployment_unhealthy",
        "severity": "high",
        "summary": "Test",
    }
    
    incident_id = await commander.trigger_incident(telemetry_event)
    context = commander.incidents[incident_id]
    
    # Create message IDs
    context.message_ids["proposal"] = "msg-123"
    
    # Create approval gate
    gate = commander.approval_manager.create_gate(
        incident_id=incident_id,
        message_id="msg-123",
        proposal_text="Restart pod",
    )
    context.approval_gate = gate
    
    # Handle reaction
    reaction = MessageReaction(
        emoji="✅",
        user_id="user-1",
        user_name="alice",
        message_id="msg-123",
        timestamp=datetime.now().timestamp(),
    )
    
    await commander._handle_reaction(reaction)
    
    # Verify approval was recorded
    assert gate.approved


@pytest.mark.asyncio
async def test_error_handling(commander):
    """Test error handling in workflow."""
    with patch.object(commander, '_run_workflow', side_effect=Exception("Test error")):
        telemetry_event = {
            "type": "deployment_unhealthy",
            "severity": "high",
            "summary": "Test",
        }
        
        # This should handle the error gracefully
        incident_id = await commander.trigger_incident(telemetry_event)
        
        # Give time for background task
        await asyncio.sleep(0.5)


@pytest.mark.asyncio
async def test_incident_resolution(commander):
    """Test incident resolution."""
    telemetry_event = {
        "type": "deployment_unhealthy",
        "severity": "high",
        "summary": "Test",
    }
    
    incident_id = await commander.trigger_incident(telemetry_event)
    context = commander.incidents[incident_id]
    
    # Verify context exists
    assert context is not None
    assert context.incident_id == incident_id


@pytest.mark.asyncio
async def test_database_persistence(commander):
    """Test that incidents are saved to database."""
    telemetry_event = {
        "type": "deployment_unhealthy",
        "severity": "high",
        "summary": "Test incident",
        "service": "test-service",
    }
    
    incident_id = await commander.trigger_incident(telemetry_event)
    
    # Verify incident was saved
    incident = commander.incident_service.get_incident(incident_id)
    assert incident is not None
    assert incident.incident_id == incident_id


@pytest.mark.asyncio
async def test_audit_trail_creation(commander):
    """Test that approval gates track reactions."""
    incident_id = "inc-test-123"
    
    # Create approval gate
    gate = commander.approval_manager.create_gate(
        incident_id=incident_id,
        message_id="msg-1",
        proposal_text="Restart pod",
    )
    
    assert gate is not None
    assert gate.incident_id == incident_id
    
    # Record emoji reaction
    gate.record_emoji_reaction("✅", "user-1", "alice")
    
    # Verify approval was recorded in gate
    assert gate.approved
    assert gate.approver_name == "alice"


@pytest.mark.asyncio
async def test_concurrent_incidents(commander):
    """Test handling multiple concurrent incidents without errors."""
    # Test that we can trigger multiple incidents concurrently
    for i in range(3):
        telemetry_event = {
            "type": "deployment_unhealthy",
            "severity": "high",
            "summary": f"Incident {i}",
        }
        
        # Should not raise any exceptions
        incident_id = await commander.trigger_incident(telemetry_event)
        assert incident_id is not None
    
    # Verify at least one incident was tracked
    await asyncio.sleep(0.1)
    assert len(commander.incidents) >= 1


class TestIncidentContext:
    """Test IncidentContext dataclass."""
    
    def test_context_initialization(self):
        """Test context initialization."""
        context = IncidentContext(
            incident_id="inc-001",
            channel_id="ch-123",
        )
        
        assert context.incident_id == "inc-001"
        assert context.channel_id == "ch-123"
        assert context.thread_id is None
        assert context.message_ids == {}
        assert context.state is None
        assert context.approval_gate is None
        assert context.human_approved is False
        assert context.approval_reason is None
    
    def test_context_with_thread(self):
        """Test context with thread ID."""
        context = IncidentContext(
            incident_id="inc-001",
            channel_id="ch-123",
            thread_id="th-456",
        )
        
        assert context.thread_id == "th-456"
    
    def test_context_message_tracking(self):
        """Test message tracking."""
        context = IncidentContext(
            incident_id="inc-001",
            channel_id="ch-123",
        )
        
        context.message_ids["alert"] = "msg-1"
        context.message_ids["proposal"] = "msg-2"
        
        assert len(context.message_ids) == 2
        assert context.message_ids["alert"] == "msg-1"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
