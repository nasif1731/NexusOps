#!/usr/bin/env python3
"""Minimal test to diagnose demo issues."""

import asyncio
import logging
import os
from dotenv import load_dotenv

from nexusops.chatops.orchestrator import NexusCommander
from nexusops.chatops.db.config import DatabaseManager
from nexusops.chatops.db.models import Base

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def main():
    load_dotenv()
    
    # Initialize database
    logger.info("Initializing database...")
    db_manager = DatabaseManager()
    Base.metadata.create_all(db_manager.engine)
    logger.info("✅ Database ready")
    
    token = os.getenv("DISCORD_TOKEN")
    channel_id = os.getenv("DISCORD_CHANNEL_ID")
    
    logger.info(f"Token: {token[:20]}...")
    logger.info(f"Channel: {channel_id}")
    
    logger.info("Creating commander...")
    commander = NexusCommander(discord_token=token, channel_id=channel_id)
    
    try:
        logger.info("Starting commander...")
        await commander.start()
        logger.info("✅ Started!")
        
        await asyncio.sleep(2)
        logger.info("Connected, now triggering incident...")
        
        event = {
            "type": "deployment_unhealthy",
            "severity": "high",
            "summary": "Test incident",
        }
        
        logger.info(f"About to call trigger_incident...")
        incident_id = await commander.trigger_incident(event)
        logger.info(f"✅ Incident triggered: {incident_id}")
        
        # Wait for workflow to complete
        await asyncio.sleep(15)
        logger.info("Done waiting")
        
    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)
    finally:
        logger.info("Stopping...")
        await commander.stop()
        logger.info("Stopped!")

if __name__ == "__main__":
    asyncio.run(main())
