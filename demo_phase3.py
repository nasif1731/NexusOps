#!/usr/bin/env python3
"""
Phase 3 Demo: End-to-end incident response through Discord ChatOps.

This demo simulates:
1. Alert received (kubernetes deployment unhealthy)
2. Investigation phase
3. Remediation proposal
4. Human approval via Discord reaction
5. Execution
6. Resolution with audit trail
"""

import asyncio
import logging
import os
from dotenv import load_dotenv

from nexusops.chatops.orchestrator import NexusCommander

# Load environment
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def demo_incident_response():
    """Run the full incident response demo."""
    
    token = os.getenv("DISCORD_TOKEN")
    channel_id = os.getenv("DISCORD_CHANNEL_ID")
    
    if not token or not channel_id:
        logger.error("❌ DISCORD_TOKEN or DISCORD_CHANNEL_ID not set in .env")
        return
    
    # Initialize orchestrator
    logger.info("🚀 Initializing NexusCommander...")
    commander = NexusCommander(discord_token=token, channel_id=channel_id)
    
    try:
        # Start listening to Discord
        logger.info("🔗 Connecting to Discord...")
        await commander.start()
        
        # Wait for connection
        await asyncio.sleep(2)
        
        # Simulate incoming alert
        logger.info("🔔 Simulating incident alert...")
        telemetry_event = {
            "type": "deployment_unhealthy",
            "severity": "high",
            "service": "api-gateway",
            "namespace": "production",
            "deployment": "api-gateway",
            "summary": "API Gateway pod crashed - 0/3 replicas running",
            "metrics": {
                "cpu": "95%",
                "memory": "2.1 Gi / 2 Gi",
                "error_rate": "45%",
            }
        }
        
        # Trigger incident
        incident_id = await commander.trigger_incident(
            telemetry_event=telemetry_event,
            channel_id=channel_id,
        )
        logger.info(f"✅ Incident triggered: {incident_id}")
        
        # Keep running for 5 minutes to allow manual approval in Discord
        logger.info("⏳ Waiting for Discord interactions (5 minutes)...")
        logger.info("💬 In Discord, you can:")
        logger.info("  - React with ✅ to approve the remediation")
        logger.info("  - React with ❌ to reject")
        logger.info("  - Type 'status' to see incident status")
        logger.info("")
        
        await asyncio.sleep(300)  # 5 minutes
        
    except KeyboardInterrupt:
        logger.info("⏹️ Demo interrupted by user")
    except Exception as e:
        logger.error(f"❌ Demo error: {e}", exc_info=True)
    finally:
        logger.info("🛑 Stopping NexusCommander...")
        await commander.stop()
        logger.info("👋 Demo complete!")


async def demo_with_auto_approval():
    """Demo with automatic approval (for testing without manual input)."""
    
    token = os.getenv("DISCORD_TOKEN")
    channel_id = os.getenv("DISCORD_CHANNEL_ID")
    
    if not token or not channel_id:
        logger.error("❌ DISCORD_TOKEN or DISCORD_CHANNEL_ID not set in .env")
        return
    
    # Initialize orchestrator
    logger.info("🚀 Initializing NexusCommander (auto-approval mode)...")
    commander = NexusCommander(discord_token=token, channel_id=channel_id)
    
    try:
        # Start listening to Discord
        logger.info("🔗 Connecting to Discord...")
        await commander.start()
        
        # Wait for connection
        await asyncio.sleep(2)
        
        # Simulate incident
        logger.info("🔔 Simulating critical incident...")
        telemetry_event = {
            "type": "deployment_unhealthy",
            "severity": "critical",
            "service": "payment-service",
            "namespace": "production",
            "deployment": "payment-api",
            "summary": "Payment service degradation - 60% error rate",
            "incident_id": "inc-payment-001",
        }
        
        incident_id = await commander.trigger_incident(telemetry_event, channel_id)
        logger.info(f"✅ Incident triggered: {incident_id}")
        
        # Simulate approval after 10 seconds
        await asyncio.sleep(10)
        logger.info("✅ Simulating automatic approval...")
        
        # In production, this would come from Discord reactions
        # For now, just get the gate and approve it
        gate = commander.approval_manager.get_gate(incident_id)
        if gate:
            gate.record_emoji_reaction("✅", "demo-user", "Demo Approver")
            logger.info("✅ Approval recorded!")
        
        # Wait for workflow to complete
        await asyncio.sleep(10)
        logger.info("✅ Workflow complete!")
        
    except Exception as e:
        logger.error(f"❌ Demo error: {e}", exc_info=True)
    finally:
        logger.info("🛑 Stopping NexusCommander...")
        await commander.stop()
        logger.info("👋 Demo complete!")


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "auto":
        # Run with auto-approval
        asyncio.run(demo_with_auto_approval())
    else:
        # Run interactive demo
        asyncio.run(demo_incident_response())
