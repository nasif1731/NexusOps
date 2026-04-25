# NexusCommander ChatOps Architecture

## Executive Summary

**NexusCommander** transforms NexusOps from a fully autonomous incident response system into a **human-in-the-loop collaborative platform**. Instead of making decisions in isolation, agents now propose actions, wait for approval, and record every decision in an immutable audit trail accessible via chat.

### Key Innovation
- **Bidirectional Chat Interface**: Discord (Gateway API) or Slack (Socket Mode)
- **Human Governance**: Incident responders approve actions via emoji reactions or text commands
- **Context Persistence**: Thread history stored in MongoDB/PostgreSQL for agent memory
- **Compliance-Ready**: SHA256 hash-chained audit logs with attribution

---

## 1. System Architecture

### 1.1 High-Level Flow

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          NEXUSCOMMANDER FLOW                            │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  [Incident Detected]                                                   │
│       ↓                                                                 │
│  [Discord/Slack Gateway] ──→ persistent WebSocket connection          │
│       ↓                                                                 │
│  [Message Normalizer] ──→ converts platform-specific data to common   │
│       ↓                                                                 │
│  [LangGraph Orchestrator] ──→ existing workflow with chat adaptations │
│       ↓                                                                 │
│  [CrewAI Agents] ──→ generate remediation proposals                   │
│       ↓                                                                 │
│  [Approval Gate] ──→ wait for human ✅ emoji or /approve command      │
│       ↓                                                                 │
│  [Audit Logger] ──→ SHA256 hash-chain: who, what, when                │
│       ↓                                                                 │
│  [Execute] ──→ apply remediation + post feedback to chat              │
│       ↓                                                                 │
│  [Thread Archive] ──→ store full conversation in database             │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

### 1.2 Component Stack

#### Backend Services (NexusOps Extensions)
```
src/nexusops/
├── chatops/                         # NEW: ChatOps layer
│   ├── __init__.py
│   ├── gateway.py                   # Discord/Slack connection manager
│   ├── normalizer.py                # Platform-agnostic message format
│   ├── intent_router.py              # NLP-based command parsing
│   ├── approval_manager.py           # Handles emoji reactions & commands
│   ├── context_manager.py            # Thread history retrieval/storage
│   ├── formatter.py                  # Convert agent output → chat messages
│   └── platforms/
│       ├── discord_adapter.py        # discord.py integration
│       └── slack_adapter.py          # slack_sdk integration
└── (existing graph/, crew/, tools/ remain unchanged)
```

#### Database Layer (NEW)
```
Database Schema:
├── incidents
│   ├── incident_id (UUID)
│   ├── channel_id (platform-specific)
│   ├── thread_ts (Slack) / message_id (Discord)
│   ├── status: detecting | proposed | approved | rejected | executed
│   ├── created_at, updated_at
│   └── metadata (JSON)
├── thread_messages
│   ├── thread_id (FK → incidents)
│   ├── author (bot | user)
│   ├── platform (discord | slack)
│   ├── message_id (platform-specific)
│   ├── content
│   ├── timestamp
│   └── reaction_count (for approval tracking)
├── approvals
│   ├── incident_id (FK)
│   ├── approver_user_id
│   ├── approval_type (emoji | command | timeout)
│   ├── approved_at
│   ├── audit_hash (SHA256 of previous record)
│   └── metadata (reaction emoji, command text)
└── audit_log (extends existing)
    ├── record_id (UUID)
    ├── action_type (proposal | approval | execution | rejection)
    ├── actor (user_id | bot_id)
    ├── details (JSON)
    ├── timestamp
    └── previous_hash (SHA256 chain)
```

#### External Services
- **Discord**: Gateway API (WebSocket)
- **Slack**: Socket Mode (WebSocket alternative)
- **LLM**: Existing Groq/OpenAI integration (unchanged)

---

## 2. Core Workflows

### 2.1 Incident Detection & Alerting

#### Scenario: Kubernetes pod crash detected

```json
[Chat Flow Timeline]

[12:00:00] **NexusOps Monitor Alert** 🚨
"Detected: nginx-deployment replicas = 0
Severity: HIGH
Incident ID: inc-12345
Investigating..."

[12:00:03] **Investigation Evidence**
"Found evidence:
• Terraform Config: image=nginx:1.20 (last changed 2 hours ago)
• Container Logs: CrashLoopBackOff - missing ConfigMap
• Related Changes: ConfigMap 'nginx-config' was updated 45min ago"

[12:00:05] **Remediation Proposal** 💡
"I propose the following sequence:
1. Scale nginx-deployment to 1 replica
2. Monitor for 30 seconds
3. If healthy, mark incident resolved

Risk: LOW (reversible, rollback available)
Estimated downtime: <2 minutes

Do you approve? React with ✅ or type /approve"

[12:00:07] @on-call reacts with ✅

[Approval Logged]
"Approval recorded:
Approver: @on-call
Time: 2026-04-23T12:00:07Z
Hash: sha256(prev_record + approver + timestamp)"

[12:00:08] **Executing Remediation**
"Applying: kubectl scale deployment nginx-deployment --replicas=1"

[12:00:10] ✅ **Success**
"Deployment recovered!
New status: 2/2 replicas ready
Monitor Agent will track for 5 minutes"

[12:00:40] **All Clear**
"Incident resolved. Summary:
├─ Duration: 40 seconds
├─ Approvals: 1
├─ Executions: 1 successful
├─ Audit Trail: 6 records (immutable)
└─ TL;DR: Replica scale fixed CrashLoop"
```

### 2.2 Natural Language Interaction

#### User asks for cluster health

```
User: "Nexus, status of production?"

[Intent Router identifies: QUERY_CLUSTER_HEALTH]

NexusOps runs Monitor Agent synchronously (30s timeout)

Bot: "Production Cluster Health ✅
├─ Nodes: 3/3 Ready
├─ Critical Pods: 12/12 Running
├─ Warnings: 1 (high-memory node-2)
└─ Last Incident: 2h ago (resolved)"
```

#### User commands remediation

```
User: "Fix the nginx crash"

[Intent Router identifies: COMMAND_REMEDIATE]

Bot: "Triggering incident response workflow for nginx...
(Sending to orchestrator)"

[Standard flow: Detect → Investigate → Propose → Await Approval]
```

### 2.3 Context Reinjection (TL;DR on New Join)

```
[Engineer joins #incidents channel]

Bot (automatic): "Welcome @engineer! Here's what you missed:
┌─────────────────────────────────┐
│ Incident: nginx-deployment      │
│ Detected: 12:00:00              │
│ Status: Resolved ✅             │
│                                 │
│ Timeline:                       │
│ • 12:00 Pod crash detected      │
│ • 12:00:03 Terraform evidence   │
│ • 12:00:05 Proposal: scale up   │
│ • 12:00:07 Approved by @on-call │
│ • 12:00:10 Fixed                │
└─────────────────────────────────┘

Full thread: [link to messages]
Audit Log: [link to immutable trail]"
```

---

## 3. Implementation Roadmap

### Phase 1: Foundation (Weeks 1-2)

**Goals**: Chat connection, message parsing, basic orchestration

#### 1.1 Dependencies
```toml
# pyproject.toml additions
dependencies = [
    # ... existing ...
    "discord.py>=2.4.0",           # Discord SDK
    "slack-sdk>=3.29.0",           # Slack SDK
    "motor>=3.3.0",                # Async MongoDB driver
    "sqlalchemy>=2.0",             # SQLAlchemy for PostgreSQL
    "asyncpg>=0.29.0",             # PostgreSQL async
]
```

#### 1.2 Directory Structure
```
src/nexusops/chatops/
├── __init__.py
├── gateway.py                    # Abstract gateway interface
├── normalizer.py                 # Message normalization
├── intent_router.py              # Command parsing
├── approval_manager.py
├── context_manager.py
├── formatter.py
├── platforms/
│   ├── __init__.py
│   ├── discord_adapter.py
│   └── slack_adapter.py
├── db/
│   ├── __init__.py
│   ├── models.py                 # SQLAlchemy models
│   ├── mongodb_store.py          # Alternative: MongoDB
│   └── migrations.py
└── exceptions.py
```

#### 1.3 Key Files to Create

**gateway.py** - Abstract interface for chat platforms
```python
# src/nexusops/chatops/gateway.py
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Callable, Optional

@dataclass
class NormalizedMessage:
    platform: str                    # 'discord' | 'slack'
    message_id: str
    thread_id: str
    author_id: str
    author_name: str
    content: str
    timestamp: float
    channel_id: str

@dataclass
class MessageReaction:
    emoji: str
    user_id: str
    user_name: str

class ChatGateway(ABC):
    @abstractmethod
    async def connect(self):
        """Establish persistent connection to chat platform."""
        pass
    
    @abstractmethod
    async def on_message(self, handler: Callable[[NormalizedMessage], None]):
        """Register message handler."""
        pass
    
    @abstractmethod
    async def on_reaction(self, handler: Callable[[MessageReaction], None]):
        """Register reaction handler."""
        pass
    
    @abstractmethod
    async def send_message(
        self,
        channel_id: str,
        content: str,
        thread_id: Optional[str] = None,
    ) -> str:
        """Send message, return platform message ID."""
        pass
    
    @abstractmethod
    async def update_message(
        self,
        message_id: str,
        channel_id: str,
        new_content: str,
    ):
        """Edit existing message."""
        pass
```

**normalizer.py** - Convert platform-specific → NexusState
```python
# src/nexusops/chatops/normalizer.py
from nexusops.chatops.gateway import NormalizedMessage
from nexusops.graph.state import NexusState

def message_to_incident_trigger(msg: NormalizedMessage) -> dict:
    """Convert chat message to incident trigger."""
    return {
        "type": "chat_trigger",
        "channel_id": msg.channel_id,
        "thread_id": msg.thread_id,
        "user_id": msg.author_id,
        "user_name": msg.author_name,
        "content": msg.content,
        "timestamp": msg.timestamp,
    }

def normalize_to_nexus_state(msg: NormalizedMessage, incident_id: str) -> NexusState:
    """Create initial NexusState from chat message."""
    return NexusState(
        incident_id=incident_id,
        telemetry_event={
            "type": "chat_command",
            "platform": msg.platform,
            "user": msg.author_name,
            "command": msg.content,
        },
        infrastructure_logs=[],
        audit_trail=[
            {
                "timestamp": msg.timestamp,
                "step": "chat_trigger",
                "actor": msg.author_id,
                "platform": msg.platform,
                "message_id": msg.message_id,
            }
        ],
    )
```

**intent_router.py** - Parse user commands
```python
# src/nexusops/chatops/intent_router.py
from enum import Enum
from dataclasses import dataclass

class IntentType(str, Enum):
    QUERY_STATUS = "query_status"
    QUERY_HEALTH = "query_health"
    COMMAND_REMEDIATE = "command_remediate"
    COMMAND_ROLLBACK = "command_rollback"
    QUERY_HISTORY = "query_history"
    UNKNOWN = "unknown"

@dataclass
class ParsedIntent:
    intent_type: IntentType
    confidence: float
    parameters: dict  # e.g., {"target": "nginx"}
    raw_input: str

async def parse_intent(user_input: str) -> ParsedIntent:
    """
    Use lightweight NLP (spacy) or regex to classify intent.
    For now: simple keyword matching.
    Future: Use local LLM (llama.cpp) for nuanced understanding.
    """
    lower = user_input.lower()
    
    # Status queries
    if any(k in lower for k in ["status", "health", "cluster", "how is"]):
        return ParsedIntent(
            intent_type=IntentType.QUERY_STATUS,
            confidence=0.95,
            parameters={},
            raw_input=user_input,
        )
    
    # Remediation commands
    if any(k in lower for k in ["fix", "scale", "restart", "recover"]):
        target = extract_target(lower)
        return ParsedIntent(
            intent_type=IntentType.COMMAND_REMEDIATE,
            confidence=0.85,
            parameters={"target": target},
            raw_input=user_input,
        )
    
    return ParsedIntent(
        intent_type=IntentType.UNKNOWN,
        confidence=0.0,
        parameters={},
        raw_input=user_input,
    )
```

### Phase 2: Approval Gates & Reactions (Weeks 3-4)

**Goals**: Implement human approval workflow with emoji reactions

#### 2.1 approval_manager.py
```python
# src/nexusops/chatops/approval_manager.py
from datetime import datetime, timedelta
from typing import Optional
import asyncio

class ApprovalGate:
    def __init__(
        self,
        incident_id: str,
        message_id: str,
        proposal_text: str,
        timeout_seconds: int = 300,  # 5 minute default
    ):
        self.incident_id = incident_id
        self.message_id = message_id
        self.proposal_text = proposal_text
        self.timeout_seconds = timeout_seconds
        self.approved = False
        self.approver_id: Optional[str] = None
        self.approval_time: Optional[datetime] = None
        
    async def wait_for_approval(self) -> bool:
        """
        Block until:
        1. User reacts with ✅ emoji → return True
        2. User types /approve → return True
        3. Timeout exceeded → return False
        4. User reacts with ❌ → return False (explicit rejection)
        """
        start_time = asyncio.get_event_loop().time()
        
        while True:
            elapsed = asyncio.get_event_loop().time() - start_time
            
            if elapsed > self.timeout_seconds:
                return False  # Timeout
            
            if self.approved:
                return True  # Approved
            
            await asyncio.sleep(1)  # Poll every second
```

#### 2.2 Database Models
```python
# src/nexusops/chatops/db/models.py
from sqlalchemy import Column, String, DateTime, Integer, JSON, Boolean
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime

Base = declarative_base()

class Incident(Base):
    __tablename__ = "incidents"
    
    incident_id = Column(String(36), primary_key=True)
    channel_id = Column(String(255))
    thread_id = Column(String(255), nullable=True)
    status = Column(String(50))  # detecting | proposed | approved | rejected | executed
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    metadata = Column(JSON)

class ThreadMessage(Base):
    __tablename__ = "thread_messages"
    
    message_id = Column(String(255), primary_key=True)
    incident_id = Column(String(36), ForeignKey("incidents.incident_id"))
    author = Column(String(50))  # 'bot' | 'user'
    platform = Column(String(50))  # 'discord' | 'slack'
    content = Column(String(4096))
    timestamp = Column(DateTime, default=datetime.utcnow)
    reaction_count = Column(Integer, default=0)

class Approval(Base):
    __tablename__ = "approvals"
    
    approval_id = Column(String(36), primary_key=True)
    incident_id = Column(String(36), ForeignKey("incidents.incident_id"))
    approver_user_id = Column(String(255))
    approval_type = Column(String(50))  # 'emoji' | 'command' | 'timeout'
    approved_at = Column(DateTime, default=datetime.utcnow)
    audit_hash = Column(String(64))  # SHA256 of previous record
    metadata = Column(JSON)  # {emoji: '✅'} or {command: '/approve'}
```

### Phase 3: Context Persistence & TL;DR (Weeks 5-6)

**Goals**: Thread history storage, context injection on channel join

#### 3.1 context_manager.py
```python
# src/nexusops/chatops/context_manager.py
import json
from datetime import datetime, timedelta

class ContextManager:
    def __init__(self, db_session):
        self.db = db_session
    
    async def get_thread_summary(self, incident_id: str) -> str:
        """Generate TL;DR for new channel joiners."""
        messages = await self.db.query(ThreadMessage).filter_by(
            incident_id=incident_id
        ).order_by(ThreadMessage.timestamp).all()
        
        if not messages:
            return "No thread history found."
        
        summary = f"""
Incident: {incident_id}
Status: [lookup from incident]
Timeline:
"""
        for msg in messages[-10:]:  # Last 10 messages
            summary += f"  • {msg.timestamp.isoformat()}: {msg.author}: {msg.content[:80]}\n"
        
        return summary
    
    async def inject_context_on_join(
        self,
        user_id: str,
        channel_id: str,
        incident_id: str,
    ) -> None:
        """Post TL;DR when user joins channel."""
        summary = await self.get_thread_summary(incident_id)
        # ... send to chat platform ...
```

### Phase 4: Audit & Immutability (Weeks 7-8)

**Goals**: SHA256 hash chain, compliance reporting

#### 4.1 Enhanced audit_log.py
```python
# src/nexusops/chatops/audit.py
import hashlib
import json
from typing import Optional

class AuditRecord:
    def __init__(
        self,
        action_type: str,  # 'proposal' | 'approval' | 'execution'
        actor: str,        # user_id or 'bot'
        incident_id: str,
        details: dict,
        previous_hash: Optional[str] = None,
    ):
        self.action_type = action_type
        self.actor = actor
        self.incident_id = incident_id
        self.details = details
        self.timestamp = datetime.utcnow().isoformat()
        self.previous_hash = previous_hash
        self.record_hash = self._compute_hash()
    
    def _compute_hash(self) -> str:
        """SHA256 of (previous_hash + action_type + actor + timestamp + details)"""
        data = f"{self.previous_hash or 'genesis'}{self.action_type}{self.actor}{self.timestamp}{json.dumps(self.details, sort_keys=True)}"
        return hashlib.sha256(data.encode()).hexdigest()
    
    def to_dict(self):
        return {
            "action_type": self.action_type,
            "actor": self.actor,
            "incident_id": self.incident_id,
            "timestamp": self.timestamp,
            "details": self.details,
            "previous_hash": self.previous_hash,
            "record_hash": self.record_hash,
        }

async def append_audit_record(
    record: AuditRecord,
    db_session,
) -> None:
    """Append immutable audit record with hash chain."""
    # Fetch last record for chain
    last_record = await db_session.query(AuditLog).filter_by(
        incident_id=record.incident_id
    ).order_by(AuditLog.timestamp.desc()).first()
    
    if last_record:
        record.previous_hash = last_record.record_hash
    
    # Store in DB
    db_log = AuditLog(**record.to_dict())
    db_session.add(db_log)
    await db_session.commit()
```

---

## 4. Integration with Existing NexusOps

### 4.1 Adapter Pattern

The LangGraph graph (`graph/build.py`) remains **unchanged**. Instead:

1. **Chat messages trigger the graph** via a new CLI command:
   ```python
   # src/nexusops/cli.py (addition)
   @app.command("run-chatops")
   async def cmd_run_chatops(
       platform: str = typer.Option("discord", help="discord | slack"),
       token: str = typer.Option(..., envvar="CHAT_TOKEN"),
   ):
       gateway = create_gateway(platform, token)
       orchestrator = ChatOpsOrchestrator(gateway, graph=build_graph())
       await orchestrator.start()
   ```

2. **Agent outputs flow through formatter** to convert JSON → chat markdown:
   ```python
   # src/nexusops/chatops/formatter.py
   def format_proposal_for_chat(proposal: dict) -> str:
       return f"""
   💡 **Remediation Proposal**
   {proposal['description']}
   
   **Actions**:
   {'\n'.join(f"• {action}" for action in proposal['actions'])}
   
   **Risk Level**: {proposal['risk_level']}
   
   Approve? React with ✅
   """
   ```

### 4.2 State Flow

```
Chat Message
    ↓
[Intent Router] → determines if query or command
    ↓
    ├→ [Query] → run Monitor agent (30s sync)
    │     └→ format_result() → send chat message
    │
    └→ [Command] → create LangGraph execution
          ↓
        [graph.invoke(state, config)]
          ↓
        [Results at each node] → post to chat
          ↓
        [Audit node] → create ApprovalGate
          ↓
        [await user reaction/command]
          ↓
        [Approval node] → execute or reject
```

---

## 5. Configuration & Deployment

### 5.1 Environment Variables

```bash
# Discord (Gateway API)
DISCORD_TOKEN=...
DISCORD_INCIDENTS_CHANNEL_ID=...
DISCORD_APPROVAL_TIMEOUT=300

# Slack (Socket Mode)
SLACK_BOT_TOKEN=...
SLACK_APP_TOKEN=...
SLACK_INCIDENTS_CHANNEL_ID=...

# Database
DATABASE_URL=postgresql://user:pass@localhost/nexusops
# OR
MONGODB_URI=mongodb://localhost:27017/nexusops

# Existing NexusOps config
OPENAI_API_KEY=...
OPENAI_BASE_URL=...
NEXUSOPS_MOCK_LLM=false
```

### 5.2 Docker Compose (Optional)

```yaml
# docker-compose.yml
version: "3.8"
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_DB: nexusops
      POSTGRES_USER: nexusops
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data

  nexusops-chatops:
    build: .
    environment:
      DATABASE_URL: postgresql://nexusops:${DB_PASSWORD}@postgres:5432/nexusops
      DISCORD_TOKEN: ${DISCORD_TOKEN}
      OPENAI_API_KEY: ${OPENAI_API_KEY}
    depends_on:
      - postgres
    command: nexusops run-chatops --platform discord

volumes:
  postgres_data:
```

---

## 6. Example Use Cases

### 6.1 "Incident Auto-Alert" Workflow

```
Time: 12:00 UTC
System: Monitor Agent detects nginx replicas = 0

[Discord #incidents Channel]

@NexusOps: 🚨 **ALERT: nginx-deployment**
Replicas: 0/2
Severity: HIGH
Investigating...

---

@NexusOps: 📋 **Investigation Results**
Found: ConfigMap mismatch (updated 45 min ago)
Evidence: terraform plan shows rollback needed
Proposal: Scale to 1 replica, revert ConfigMap

Risk: LOW (reversible)
Downtime: <2 min

React with ✅ to approve, or type `/reject`

---

[User @alice reacts with ✅]

@NexusOps: ✅ **Approved by @alice**
Executing...

kubectl scale deployment nginx-deployment --replicas=1
kubectl apply -f config/nginx-configmap.yaml

Result: SUCCESS (2/2 replicas ready)
Incident resolved in 2 minutes.

---

[Audit Trail Available]
View immutable log: `/audit-log inc-12345`
```

### 6.2 "Proactive Health Check" Workflow

```
User: @NexusOps status production

@NexusOps: 🔍 Scanning cluster...

✅ **Cluster Health**
├─ Nodes: 3/3 Ready
├─ Critical Pods: 12/12 Running
├─ Warnings: 1
│  └─ Node-2: 82% memory usage
├─ Last Incident: 2h ago (resolved)
└─ Trend: Stable

Would you like me to:
1. Proactively scale node-2?
2. Review recent config changes?
3. Drain and reboot node-2?

Type: `/scale`, `/review`, or `/drain`
```

---

## 7. Testing Strategy

### 7.1 Unit Tests

```python
# tests/chatops/test_intent_router.py
@pytest.mark.asyncio
async def test_parse_intent_status_query():
    intent = await parse_intent("What's the status of production?")
    assert intent.intent_type == IntentType.QUERY_STATUS
    assert intent.confidence > 0.9

@pytest.mark.asyncio
async def test_parse_intent_remediate():
    intent = await parse_intent("Fix the nginx crash")
    assert intent.intent_type == IntentType.COMMAND_REMEDIATE
    assert intent.parameters.get("target") == "nginx"
```

### 7.2 Integration Tests

```python
# tests/chatops/test_approval_gate.py
@pytest.mark.asyncio
async def test_approval_gate_emoji_reaction():
    gate = ApprovalGate(incident_id="test-1", message_id="msg-1", proposal_text="test")
    
    # Simulate reaction
    task = asyncio.create_task(gate.wait_for_approval())
    await asyncio.sleep(0.1)
    gate.approved = True
    gate.approver_id = "user-123"
    
    result = await task
    assert result is True
```

### 7.3 End-to-End Tests

```python
# tests/chatops/test_e2e_incident.py
@pytest.mark.asyncio
async def test_full_incident_flow_with_discord_mock(discord_mock):
    """
    Simulate: alert → investigation → proposal → approval → execution
    """
    orchestrator = ChatOpsOrchestrator(discord_mock, graph=build_graph())
    
    # Simulate monitor alert
    alert_msg = NormalizedMessage(
        platform="discord",
        message_id="msg-1",
        thread_id=None,
        author_id="monitor",
        author_name="Monitor",
        content="nginx-deployment replicas=0",
        timestamp=time.time(),
        channel_id="incidents",
    )
    
    # Process through orchestrator
    await orchestrator.handle_message(alert_msg)
    
    # Verify proposal was sent
    assert discord_mock.sent_messages[-1].content.startswith("💡 **Remediation Proposal**")
    
    # Simulate user approval
    await orchestrator.handle_reaction(MessageReaction(
        emoji="✅",
        user_id="user-123",
        user_name="alice",
    ))
    
    # Verify execution occurred
    assert any("kubectl scale" in msg.content for msg in discord_mock.sent_messages)
```

---

## 8. Security Considerations

### 8.1 Authentication & Authorization

```python
# src/nexusops/chatops/auth.py
from typing import Set

class ChannelACL:
    ADMIN_CHANNELS = {"#incidents-escalation"}
    OPERATOR_CHANNELS = {"#incidents", "#on-call"}
    READONLY_CHANNELS = {"#alerts", "#announcements"}

async def check_user_permission(
    user_id: str,
    channel_id: str,
    action: str,  # 'approve' | 'reject' | 'view'
) -> bool:
    """
    Validate that user has permission to perform action in channel.
    
    Approval gate: only users in ADMIN_CHANNELS or with 'on-call' role
    """
    if action == "approve":
        return check_on_call_role(user_id)
    return True
```

### 8.2 Secret Management

- **Never log API keys** to audit trail
- **Mask credentials** in chat messages: `ConfigMap updated: password=***`
- **Use short-lived tokens** for approval gates (5 min default)

### 8.3 Rate Limiting

```python
# Prevent spam approvals or rapid-fire commands
APPROVAL_RATE_LIMIT = 5  # max 5 approvals per minute per user
COMMAND_RATE_LIMIT = 10  # max 10 commands per minute per user
```

---

## 9. Success Metrics

### 9.1 Feature Completeness
- [ ] Discord/Slack message receive & send
- [ ] Intent parsing (status, remediate, rollback)
- [ ] Approval gate with emoji/command
- [ ] Audit trail with hash chain
- [ ] Thread history persistence
- [ ] TL;DR injection on channel join
- [ ] Error handling & retry logic

### 9.2 Operational Metrics
- **MTTR (Mean Time to Remediate)**: Track time from alert → approval → execution
- **Approval Rate**: % of proposals approved vs. rejected
- **Audit Coverage**: Verify every action is logged
- **User Satisfaction**: Survey responders on chat UX

### 9.3 Compliance Metrics
- **Audit Trail Integrity**: Verify SHA256 chain is unbroken
- **Approval Attribution**: Every approval has signed approver_id
- **Action Traceability**: Every kubectl/terraform action maps to chat message

---

## 10. Future Enhancements

1. **Advanced NLP**: Local LLM (llama.cpp) for nuanced intent understanding
2. **Incident Auto-Escalation**: Escalate to on-call if approval timeout exceeded
3. **Multi-Platform**: Support Teams, Mattermost, etc.
4. **Webhooks**: Notify external incident management (PagerDuty, Opsgenie)
5. **Analytics Dashboard**: Real-time incident metrics + audit reports
6. **ML-Powered Approval Automation**: Learn which proposals users typically approve
7. **Rollback Automation**: Auto-revert if health metrics degrade post-fix

---

## Appendix: File Checklist

```
Phase 1: Foundation
├── src/nexusops/chatops/__init__.py
├── src/nexusops/chatops/gateway.py
├── src/nexusops/chatops/normalizer.py
├── src/nexusops/chatops/intent_router.py
├── src/nexusops/chatops/formatter.py
├── src/nexusops/chatops/platforms/discord_adapter.py
├── src/nexusops/chatops/platforms/slack_adapter.py
├── src/nexusops/chatops/db/models.py
├── src/nexusops/chatops/db/mongodb_store.py
└── tests/chatops/test_gateway.py

Phase 2: Approval Gates
├── src/nexusops/chatops/approval_manager.py
├── src/nexusops/chatops/db/migrations/001_create_approvals.py
└── tests/chatops/test_approval_manager.py

Phase 3: Context
├── src/nexusops/chatops/context_manager.py
└── tests/chatops/test_context_manager.py

Phase 4: Audit
├── src/nexusops/chatops/audit.py
└── tests/chatops/test_audit.py

Phase 5: CLI & Orchestration
├── src/nexusops/cli.py (update)
├── src/nexusops/chatops/orchestrator.py
└── tests/chatops/test_orchestrator.py
```

---

**Next Steps**: Begin Phase 1 implementation. Start with gateway.py and Discord adapter.
