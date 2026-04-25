#!/usr/bin/env python3
"""Test sending messages to Discord."""

import asyncio
import os
from dotenv import load_dotenv
from nexusops.chatops.platforms.discord_adapter import DiscordAdapter

load_dotenv()

async def main():
    token = os.getenv("DISCORD_TOKEN")
    channel_id = os.getenv("DISCORD_CHANNEL_ID") or input("📍 Enter Discord Channel ID: ").strip()
    
    if not token:
        print("❌ DISCORD_TOKEN not found in .env")
        return
    
    if not channel_id:
        print("❌ Channel ID required")
        return
    
    adapter = DiscordAdapter(token=token)
    
    try:
        print("🔗 Connecting to Discord...")
        # Connect in background
        connect_task = asyncio.create_task(adapter.connect())
        
        # Wait a bit for connection
        await asyncio.sleep(3)
        
        # Send message
        print("📤 Sending message...")
        msg_id = await adapter.send_message(
            channel_id=channel_id,
            content="🤖 **NexusCommander Online!**\n\nThis is a test message from the ChatOps system."
        )
        print(f"✅ Message sent! ID: {msg_id}")
        
        # Update message
        await asyncio.sleep(2)
        print("✏️  Updating message...")
        await adapter.update_message(
            channel_id=channel_id,
            message_id=msg_id,
            new_content="🤖 **NexusCommander Online!** ✨\n\nMessage updated successfully!"
        )
        print("✅ Message updated!")
        
        # Add reaction
        await asyncio.sleep(2)
        print("👍 Adding reaction...")
        await adapter.add_reaction(
            channel_id=channel_id,
            message_id=msg_id,
            emoji="✅"
        )
        print("✅ Reaction added!")
        
        # Keep running for a bit
        await asyncio.sleep(2)
        
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        print("🔌 Disconnecting...")
        await adapter.disconnect()
        print("👋 Done!")

if __name__ == "__main__":
    asyncio.run(main())
