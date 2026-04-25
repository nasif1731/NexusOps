"""
Phase 3: NexusCommander Orchestrator

Integrates Discord ChatOps with LangGraph workflow and CrewAI agents
for complete human-in-the-loop incident response.

Flow:
1. Alert received
2. Start LangGraph workflow
3. Stream investigation to Discord
4. Pause at audit node
5. Get human approval via Discord reaction/command
6. Execute remediation
7. Send results to Discord
8. Store complete audit trail
"""

import asyncio
import inspect
import logging
from datetime import datetime
from typing import Optional, Dict, Any, Callable
from dataclasses import dataclass

from nexusops.graph.build import build_graph
from nexusops.graph.state import NexusState
from nexusops.chatops.intent_router import IntentRouter, IntentType
from nexusops.chatops.platforms.discord_adapter import DiscordAdapter
from nexusops.chatops.formatter import MessageFormatter
from nexusops.chatops.db.config import get_session
from nexusops.chatops.db.service import IncidentService, ApprovalService, MessageService
from nexusops.chatops.db.context_manager import PersistentContextManager
from nexusops.chatops.db.approval_manager import PersistentApprovalManager

logger = logging.getLogger(__name__)


@dataclass
class IncidentContext:
    """Context for an ongoing incident."""

    incident_id: str
    channel_id: str
    thread_id: Optional[str] = None
    message_ids: Dict[str, str] = None  # message_type -> message_id
    state: Optional[NexusState] = None
    approval_gate: Optional[Any] = None  # PersistentApprovalGate
    human_approved: bool = False
    approval_reason: Optional[str] = None

    def __post_init__(self):
        if self.message_ids is None:
            self.message_ids = {}


class NexusCommander:
    """
    Main orchestrator integrating ChatOps, LangGraph, and CrewAI.
    
    Coordinates:
    - Discord message handling
    - Intent parsing
    - LangGraph workflow execution
    - Human approvals
    - Database persistence
    """

    def __init__(
        self,
        discord_token: str,
        channel_id: str,
    ):
        """
        Initialize NexusCommander.
        
        Args:
            discord_token: Discord bot token
            channel_id: Default channel ID for alerts
        """
        self.discord = DiscordAdapter(token=discord_token)
        self.intent_router = IntentRouter()
        self.default_channel_id = channel_id
        self.graph = build_graph()

        # Incident tracking
        self.incidents: Dict[str, IncidentContext] = {}

        # Database session
        self.session = get_session()
        self.incident_service = IncidentService(self.session)
        self.approval_service = ApprovalService(self.session)
        self.message_service = MessageService(self.session)
        self.context_manager = PersistentContextManager(self.session)
        self.approval_manager = PersistentApprovalManager(self.session)

    async def start(self):
        """Start the orchestrator."""
        logger.info("🚀 Starting NexusCommander...")

        # Register handlers
        self.discord.on_message(self._handle_message)
        self.discord.on_reaction(self._handle_reaction)

        # Connect to Discord
        await self.discord.connect()

    async def stop(self):
        """Stop the orchestrator."""
        logger.info("🛑 Stopping NexusCommander...")
        await self.discord.disconnect()

    async def trigger_incident(
        self,
        telemetry_event: Dict[str, Any],
        channel_id: Optional[str] = None,
    ) -> str:
        """
        Trigger an incident from a telemetry event.
        
        Args:
            telemetry_event: Alert/event data
            channel_id: Discord channel to use (default: configured channel)
            
        Returns:
            Incident ID
        """
        channel_id = channel_id or self.default_channel_id
        incident_id = telemetry_event.get("incident_id", f"inc-{datetime.now().timestamp()}")

        logger.info(f"🔔 Incident triggered: {incident_id}")

        # Create incident context
        context = IncidentContext(
            incident_id=incident_id,
            channel_id=channel_id,
        )
        self.incidents[incident_id] = context

        # Store in database
        self.incident_service.create_incident(
            incident_id=incident_id,
            channel_id=channel_id,
            metadata=telemetry_event,
        )

        # Send initial alert to Discord
        alert_msg = MessageFormatter.format_alert(
            incident_id=incident_id,
            alert_data=telemetry_event,
        )
        msg_id = await self.discord.send_message(
            channel_id=channel_id,
            content=alert_msg,
        )
        context.message_ids["alert"] = msg_id

        # Log message
        await self.context_manager.add_message(
            incident_id=incident_id,
            message_id=msg_id,
            author="bot",
            platform="discord",
            content=alert_msg,
        )

        # Start workflow in background
        asyncio.create_task(self._run_workflow(incident_id, telemetry_event))

        return incident_id

    async def _run_workflow(self, incident_id: str, telemetry_event: Dict[str, Any]):
        """
        Run LangGraph workflow and handle Discord interactions.
        """
        context = self.incidents[incident_id]

        try:
            # Initialize workflow state
            state: NexusState = {
                "incident_id": incident_id,
                "telemetry_event": telemetry_event,
                "audit_trail": [],
                "messages": [],
                "infrastructure_logs": [],
            }

            logger.info(f"▶️ Starting workflow for {incident_id}")

            # Run workflow steps - now using async for with async generator
            async for step_name, state in self._run_graph_step(state):
                logger.info(f"📍 Step: {step_name}")

                # Update incident state
                context.state = state

                # Handle different steps
                if step_name == "investigate":
                    await self._handle_investigate_step(incident_id, state)
                elif step_name == "remediate_plan":
                    await self._handle_remediate_plan_step(incident_id, state)
                elif step_name == "audit":
                    await self._handle_audit_step(incident_id, state)
                elif step_name == "execute":
                    await self._handle_execute_step(incident_id, state)
                elif step_name == "reject":
                    await self._handle_reject_step(incident_id, state)

            logger.info(f"✅ Workflow complete for {incident_id}")
            await self._handle_incident_resolved(incident_id, state)

        except Exception as e:
            logger.error(f"❌ Workflow error for {incident_id}: {e}", exc_info=True)
            await self._send_error_message(incident_id, str(e))

    async def _run_graph_step(self, state: NexusState):
        """
        Run LangGraph workflow step by step, yielding after each node.
        
        Async generator that handles both sync and async node functions.
        
        Yields:
            (node_name, state) tuples
        """
        input_state = state
        
        # For demo purposes, we'll manually step through the graph
        # In production, use graph.stream() with proper stream handling
        current_node = "supervisor"
        
        while current_node and current_node != "__end__":
            # Get node function
            node_func = None
            if current_node == "supervisor":
                from nexusops.graph.nodes import supervisor_node
                node_func = supervisor_node
            elif current_node == "monitor":
                from nexusops.graph.nodes import monitor_node
                node_func = monitor_node
            elif current_node == "investigate":
                from nexusops.graph.nodes import investigate_node
                node_func = investigate_node
            elif current_node == "remediate_plan":
                from nexusops.graph.nodes import remediate_plan_node
                node_func = remediate_plan_node
            elif current_node == "audit":
                from nexusops.graph.nodes import audit_node
                node_func = audit_node
            elif current_node == "execute":
                from nexusops.graph.nodes import execute_remediation_node
                node_func = execute_remediation_node
            elif current_node == "reject":
                from nexusops.graph.nodes import reject_node
                node_func = reject_node
            
            if not node_func:
                break
            
            # Execute node - handle both sync and async functions
            result = node_func(input_state)
            
            # If the result is a coroutine, await it
            if inspect.iscoroutine(result):
                result = await result
            
            # Update state with result
            if isinstance(result, dict):
                input_state.update(result)
            
            # Yield this step
            yield (current_node, input_state)
            
            # Determine next node
            next_route = input_state.get("next_route")
            if current_node == "supervisor":
                current_node = "monitor" if next_route == "continue" else None
            elif current_node == "monitor":
                current_node = "investigate"
            elif current_node == "investigate":
                current_node = "remediate_plan"
            elif current_node == "remediate_plan":
                current_node = "audit"
            elif current_node == "audit":
                # Check audit result
                audit_decision = input_state.get("audit_decision")
                if audit_decision == "approved":
                    current_node = "execute"
                else:
                    current_node = "reject"
            else:
                current_node = None

    async def _handle_investigate_step(self, incident_id: str, state: NexusState):
        """Handle investigation phase."""
        context = self.incidents[incident_id]
        
        # Format investigation results
        evidence = {
            "infrastructure_context": state.get("infrastructure_logs", []),
            "error_indicators": [state.get("incident_status", "unknown")],
        }
        
        investigation = MessageFormatter.format_investigation_results(
            incident_id=incident_id,
            evidence=evidence,
        )
        
        # Send to Discord
        msg_id = await self.discord.send_message(
            channel_id=context.channel_id,
            content=investigation,
            thread_id=context.thread_id,
        )
        context.message_ids["investigation"] = msg_id
        
        # Log
        await self.context_manager.add_message(
            incident_id=incident_id,
            message_id=msg_id,
            author="bot",
            platform="discord",
            content=investigation,
        )

    async def _handle_remediate_plan_step(self, incident_id: str, state: NexusState):
        """Handle remediation proposal phase."""
        context = self.incidents[incident_id]
        
        # Format proposal
        proposal_dict = {
            "description": "Analyzing remediation options...",
            "actions": state.get("proposed_actions", ["Restart affected service", "Monitor recovery"]),
            "risk_level": "medium",
            "estimated_impact": "Service will be temporarily unavailable during remediation",
        }
        
        proposal = MessageFormatter.format_remediation_proposal(
            incident_id=incident_id,
            proposal=proposal_dict,
        )
        
        # Send to Discord
        msg_id = await self.discord.send_message(
            channel_id=context.channel_id,
            content=proposal,
            thread_id=context.thread_id,
        )
        context.message_ids["proposal"] = msg_id
        
        # Log
        await self.context_manager.add_message(
            incident_id=incident_id,
            message_id=msg_id,
            author="bot",
            platform="discord",
            content=proposal,
        )

    async def _handle_audit_step(self, incident_id: str, state: NexusState):
        """Handle audit/approval phase - wait for human approval."""
        context = self.incidents[incident_id]
        proposal = state.get("proposed_actions", [{}])[0].get("description", "Unknown action")
        
        logger.info(f"⏸️ Waiting for approval on {incident_id}")
        
        # Create approval gate
        msg_id = context.message_ids["proposal"]
        gate = self.approval_manager.create_gate(
            incident_id=incident_id,
            message_id=msg_id,
            proposal_text=proposal,
            timeout_seconds=300,  # 5 minutes
        )
        context.approval_gate = gate
        
        # Send approval request
        approval_msg = f"""
🤔 **Approval Needed**

React with:
- ✅ to approve and execute
- ❌ to reject

Timeout: 5 minutes
"""
        await self.discord.send_message(
            channel_id=context.channel_id,
            content=approval_msg,
            thread_id=context.thread_id,
        )
        
        # Wait for approval (with timeout)
        approved = await gate.wait_for_approval()
        
        if approved:
            context.human_approved = True
            state["audit_decision"] = "approved"
            
            # Send confirmation
            confirm_msg = MessageFormatter.format_approval_recorded(
                incident_id=incident_id,
                approver_name=gate.approver_name,
                approval_type="emoji",
                timestamp=datetime.utcnow().isoformat(),
            )
            await self.discord.send_message(
                channel_id=context.channel_id,
                content=confirm_msg,
                thread_id=context.thread_id,
            )
        else:
            state["audit_decision"] = "rejected"
            context.approval_reason = gate.rejection_reason
            
            # Send rejection
            reject_msg = MessageFormatter.format_rejection(
                incident_id=incident_id,
                rejector_name="System",
                reason=gate.rejection_reason or "No response within timeout",
            )
            await self.discord.send_message(
                channel_id=context.channel_id,
                content=reject_msg,
                thread_id=context.thread_id,
            )

    async def _handle_execute_step(self, incident_id: str, state: NexusState):
        """Handle execution phase."""
        context = self.incidents[incident_id]
        
        # Send execution start message
        exec_msg = MessageFormatter.format_execution_started(
            incident_id=incident_id,
            actions=state.get("proposed_actions", []),
        )
        await self.discord.send_message(
            channel_id=context.channel_id,
            content=exec_msg,
            thread_id=context.thread_id,
        )
        
        # In real scenario, execution happens here
        # For demo, just simulate
        result_msg = MessageFormatter.format_execution_result(
            incident_id=incident_id,
            success=True,
            result={
                "summary": "Remediation executed successfully",
                "outputs": ["✅ Service restored", "✅ Monitoring active"],
            },
        )
        await self.discord.send_message(
            channel_id=context.channel_id,
            content=result_msg,
            thread_id=context.thread_id,
        )

    async def _handle_reject_step(self, incident_id: str, state: NexusState):
        """Handle rejection phase."""
        context = self.incidents[incident_id]
        
        reject_msg = MessageFormatter.format_rejection(
            incident_id=incident_id,
            rejector_name="System",
            reason=context.approval_reason or "Incident rejected",
        )
        await self.discord.send_message(
            channel_id=context.channel_id,
            content=reject_msg,
            thread_id=context.thread_id,
        )

    async def _handle_incident_resolved(self, incident_id: str, state: NexusState):
        """Handle incident resolution."""
        context = self.incidents[incident_id]
        
        # Update incident status in database
        self.incident_service.update_incident_status(incident_id, "resolved")
        
        # Send resolution summary
        summary = MessageFormatter.format_incident_resolved(
            incident_id=incident_id,
            duration_seconds=300,  # Mock
            metrics={
                "final_status": "RESOLVED",
                "approvals_count": 1,
                "executions_count": 1,
                "audit_records_count": 5,
            },
        )
        await self.discord.send_message(
            channel_id=context.channel_id,
            content=summary,
            thread_id=context.thread_id,
        )

    async def _send_error_message(self, incident_id: str, error: str):
        """Send error message to Discord."""
        context = self.incidents.get(incident_id)
        if context:
            msg = f"❌ **Error in incident {incident_id}**: {error}"
            await self.discord.send_message(
                channel_id=context.channel_id,
                content=msg,
                thread_id=context.thread_id,
            )

    async def _handle_message(self, msg):
        """Handle Discord messages."""
        logger.info(f"💬 Message from {msg.author_name}: {msg.content}")
        
        # Parse intent
        intent = await self.intent_router.parse(msg.content)
        logger.info(f"   Intent: {intent.intent_type} (confidence: {intent.confidence})")
        
        # Route based on intent
        if intent.intent_type == IntentType.QUERY_STATUS:
            await self._handle_status_query(msg)
        elif intent.intent_type == IntentType.QUERY_HISTORY:
            await self._handle_history_query(msg)

    async def _handle_status_query(self, msg):
        """Handle status query."""
        active = self.approval_manager.get_active_gates()
        status_msg = f"**Active incidents**: {len(active)}\n"
        for incident_id in active:
            gate_status = self.approval_manager.get_gate_status(incident_id)
            status_msg += f"- {incident_id}: {gate_status}\n"
        
        await self.discord.send_message(
            channel_id=msg.channel_id,
            content=status_msg or "No active incidents",
        )

    async def _handle_history_query(self, msg):
        """Handle history query."""
        # Show recent incidents
        history_msg = "**Recent incidents**:\n"
        for incident_id, context in list(self.incidents.items())[-5:]:
            history_msg += f"- {incident_id}: {context.state.get('incident_status', 'unknown')}\n"
        
        await self.discord.send_message(
            channel_id=msg.channel_id,
            content=history_msg or "No incident history",
        )

    async def _handle_reaction(self, reaction):
        """Handle Discord reactions."""
        logger.info(f"👍 Reaction {reaction.emoji} on message {reaction.message_id}")
        
        # Find incident with this message
        for incident_id, context in self.incidents.items():
            if reaction.message_id == context.message_ids.get("proposal"):
                # Route to approval gate
                self.approval_manager.process_emoji_reaction(
                    incident_id=incident_id,
                    emoji=reaction.emoji,
                    user_id=reaction.user_id,
                    user_name=reaction.user_name,
                )
                logger.info(f"✅ Approval recorded for {incident_id}")
                break
