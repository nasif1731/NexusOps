#!/usr/bin/env python3
"""Test Discord connection for NexusCommander."""

import asyncio
import logging
import os
from dotenv import load_dotenv
from nexusops.chatops.platforms.discord_adapter import DiscordAdapter

# Load environment variables
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def main():
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        logger.error("❌ DISCORD_TOKEN not found in .env file")
        return
    
    logger.info("🚀 Initializing Discord adapter...")
    adapter = DiscordAdapter(token=token)
    
    # Register message handler
    message_count = 0
    
    async def on_message(msg):
        nonlocal message_count
        message_count += 1
        logger.info(f"📨 Message #{message_count}")
        logger.info(f"   Author: {msg.author_name} ({msg.author_id})")
        logger.info(f"   Channel: {msg.channel_name} ({msg.channel_id})")
        logger.info(f"   Content: {msg.content[:100]}")
    
    # Register reaction handler
    async def on_reaction(reaction):
        logger.info(f"👍 Reaction: {reaction.emoji} on message {reaction.message_id}")
        logger.info(f"   By: {reaction.user_name} ({reaction.user_id})")
    
    adapter.on_message(on_message)
    adapter.on_reaction(on_reaction)
    
    try:
        logger.info("🔗 Connecting to Discord...")
        await adapter.connect()
        
        # Keep running for 30 seconds to receive messages
        logger.info("✅ Connected! Listening for messages for 30 seconds...")
        logger.info("💬 Try sending a message in any channel the bot can see")
        await asyncio.sleep(30)
        
    except Exception as e:
        logger.error(f"❌ Connection failed: {e}")
    finally:
        logger.info("🔌 Disconnecting...")
        await adapter.disconnect()
        logger.info("👋 Disconnected")

if __name__ == "__main__":
    asyncio.run(main())
