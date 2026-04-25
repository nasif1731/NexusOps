# NexusCommander ChatOps - Quick Start Guide

## Overview

This guide walks you through implementing the NexusCommander ChatOps layer for NexusOps. The system transforms autonomous incident response into a collaborative, human-in-the-loop workflow via Discord or Slack.

## Prerequisites

- Python 3.11+
- NexusOps installed: `pip install -e "."`
- Discord or Slack workspace access
- PostgreSQL (for Phase 2 database support; Phase 1 uses in-memory storage)

## Phase 1: Foundation & Discord Integration

### Step 1: Install Dependencies

```bash
# Install chatops extras
pip install -e ".[chatops]"

# Or install individually
pip install discord.py>=2.4.0 slack-sdk>=3.29.0 sqlalchemy>=2.0
```

### Step 2: Create Discord Bot

1. **Go to Discord Developer Portal**: https://discord.com/developers/applications
2. **Create a new application** (e.g., "NexusCommander")
3. **Create a Bot** in the "Bot" section
4. **Enable Intents**:
   - ✅ Message Content Intent
   - ✅ Reaction Intents
   - ✅ Message Intents
5. **Copy Bot Token** (you'll need this for `DISCORD_TOKEN`)
6. **Set Permissions**:
   - View Channels
   - Send Messages
   - Manage Messages
   - Add Reactions
   - Read Message History
7. **Generate OAuth2 URL** (Scopes: `bot`, Permissions: from above)
8. **Invite bot to your Discord server** using the OAuth2 URL

### Step 3: Configure Environment

Create `.env` file:

```bash
# Discord Configuration
DISCORD_TOKEN=your_bot_token_here
DISCORD_INCIDENTS_CHANNEL_ID=1234567890  # Get from Discord
DISCORD_APPROVAL_TIMEOUT=300  # 5 minutes

# Existing NexusOps Config
OPENAI_API_KEY=sk_...
OPENAI_BASE_URL=https://api.groq.com/openai/v1
OPENAI_MODEL=llama-3.3-70b-versatile
NEXUSOPS_MOCK_LLM=false
```

**How to get Discord Channel ID:**
- Enable Developer Mode in Discord (Settings → Advanced → Developer Mode)
- Right-click channel → "Copy ID"

### Step 4: Test Discord Connection

```python
# test_discord_connection.py
import asyncio
import logging
from nexusops.chatops.platforms.discord_adapter import DiscordAdapter

logging.basicConfig(level=logging.INFO)

async def main():
    adapter = DiscordAdapter(token="your_token_here")
    
    # Register handlers
    async def on_message(msg):
        print(f"Received: {msg.author_name}: {msg.content}")
    
    adapter.on_message(on_message)
    
    # Connect
    await adapter.connect()

if __name__ == "__main__":
    asyncio.run(main())
```

Run:

```bash
python test_discord_connection.py
```

You should see: `Discord bot ready as NexusCommander#...`

### Step 5: Test Intent Router

```python
# test_intent_router.py
import asyncio
from nexusops.chatops.intent_router import IntentRouter

async def main():
    router = IntentRouter()
    
    test_inputs = [
        "What's the status?",
        "Fix the nginx crash",
        "/approve",
        "Rollback the config",
    ]
    
    for input_text in test_inputs:
        intent = await router.parse(input_text)
        print(f"Input: {input_text}")
        print(f"  Intent: {intent.intent_type}")
        print(f"  Confidence: {intent.confidence}")
        print(f"  Parameters: {intent.parameters}")
        print()

if __name__ == "__main__":
    asyncio.run(main())
```

Expected output:

```
Input: What's the status?
  Intent: IntentType.QUERY_STATUS
  Confidence: 0.9
  Parameters: {'target': None}

Input: Fix the nginx crash
  Intent: IntentType.COMMAND_REMEDIATE
  Confidence: 0.85
  Parameters: {'target': 'nginx'}

Input: /approve
  Intent: IntentType.COMMAND_APPROVE
  Confidence: 0.98
  Parameters: {}

Input: Rollback the config
  Intent: IntentType.COMMAND_ROLLBACK
  Confidence: 0.85
  Parameters: {'target': None}
```

### Step 6: Test Approval Gates

```python
# test_approval_gate.py
import asyncio
from nexusops.chatops.approval_manager import ApprovalGate

async def main():
    gate = ApprovalGate(
        incident_id="test-inc-1",
        message_id="msg-123",
        proposal_text="Scale to 1 replica",
        timeout_seconds=2,
    )
    
    # Simulate approval in background
    async def approve_after_delay():
        await asyncio.sleep(0.5)
        gate.record_emoji_reaction("✅", "user-123", "alice")
        print("✅ Approval recorded!")
    
    # Start approval task
    task = asyncio.create_task(approve_after_delay())
    
    # Wait for approval (blocking)
    print("Waiting for approval...")
    result = await gate.wait_for_approval()
    
    await task
    
    print(f"Approval result: {result}")
    print(f"Approver: {gate.approver_name}")

if __name__ == "__main__":
    asyncio.run(main())
```

Expected output:

```
Waiting for approval...
✅ Approval recorded!
Approval result: True
Approver: alice
```

### Step 7: Run Unit Tests

```bash
# Install test dependencies
pip install pytest pytest-asyncio

# Run intent router tests
pytest tests/chatops/test_intent_router.py -v

# Run approval manager tests
pytest tests/chatops/test_approval_manager.py -v

# Run all chatops tests
pytest tests/chatops/ -v
```

## Phase 2: Full ChatOps Orchestrator (Coming Soon)

Will integrate:
- LangGraph execution with chat messages
- Database persistence (incidents, approvals, audit logs)
- SHA256 hash-chained audit trail
- Context injection (TL;DR on channel join)
- Message formatting from agent outputs

## Phase 3: Slack Support (Future)

Will implement SlackAdapter using Socket Mode instead of Gateway API.

## Troubleshooting

### Bot not responding to messages

**Check:**
1. Bot is actually in your Discord server
2. Bot has "Send Messages" and "Read Message History" permissions
3. Message Content Intent is enabled (Settings → Bot → Intents)
4. Channel is not in a category the bot can't access

**Debug:**
```python
# Check bot permissions
@bot.event
async def on_ready():
    for guild in bot.guilds:
        print(f"Guild: {guild.name} ({guild.id})")
        for channel in guild.channels:
            if isinstance(channel, discord.TextChannel):
                perms = channel.permissions_for(guild.me)
                print(f"  {channel.name}: send_messages={perms.send_messages}")
```

### Reactions not being detected

**Check:**
1. Reaction Intents are enabled in Developer Portal
2. Bot has "Add Reactions" permission

### Intent parsing not working

**Check:**
1. Input text is lowercase before keyword matching
2. Confidence scores make sense (0.0-1.0)
3. Keywords are in `intent_router.py` dicts

## Next Steps

1. **Implement Phase 2**: Database models and persistence
2. **Implement Phase 3**: Full orchestrator integration with LangGraph
3. **Add Slack support**: SlackAdapter implementation
4. **Deploy**: Docker container with PostgreSQL

## Architecture Diagram

```
Discord/Slack Message
       ↓
[DiscordAdapter] → NormalizedMessage
       ↓
[IntentRouter] → ParsedIntent
       ↓
[LangGraph Graph] (future)
       ↓
[CrewAI Agents] (existing)
       ↓
[Formatters] → Markdown
       ↓
[Discord/Slack] → Post to channel
```

## References

- [CHATOPS_ARCHITECTURE.md](./CHATOPS_ARCHITECTURE.md) - Full system design
- [discord.py Documentation](https://discordpy.readthedocs.io/)
- [slack-sdk Documentation](https://slack.dev/python-slack-sdk/)
- NexusOps Graph: [src/nexusops/graph/](../src/nexusops/graph/)
- CrewAI Agents: [src/nexusops/crew/](../src/nexusops/crew/)

---

**Questions?** Check the test files for working examples!
