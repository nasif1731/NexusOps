# NexusCommander Implementation Roadmap

## Executive Summary

**NexusCommander** transforms NexusOps from fully autonomous to human-in-the-loop incident response via Discord/Slack chat integration. This document provides a complete implementation roadmap with phased deliverables, success metrics, and architecture decisions.

---

## Project Overview

| Aspect | Details |
|--------|---------|
| **Goal** | Human-in-the-loop incident response via chat (Discord/Slack) |
| **Base Platform** | NexusOps (LangGraph + CrewAI + Kubernetes) |
| **Key Innovation** | Immutable audit trail with emoji/command-based approval gates |
| **Timeline** | 8 weeks (5 phases, 2 weeks each) |
| **Team** | 2-3 engineers (1 full-stack, 1 infra, 1 backend) |
| **Success Metric** | MTTR reduction by 40%, 100% approval attribution in audit logs |

---

## Phase Breakdown

### **Phase 1: Foundation & Discord Gateway (Weeks 1-2)**

#### Objectives
- ✅ Establish persistent Discord WebSocket connection
- ✅ Parse user messages into structured intents
- ✅ Create approval gate with emoji reaction support
- ✅ Write unit tests for core components

#### Deliverables

| File | Purpose | Status |
|------|---------|--------|
| `src/nexusops/chatops/gateway.py` | Abstract ChatGateway interface | ✅ Complete |
| `src/nexusops/chatops/platforms/discord_adapter.py` | Discord (Gateway API) implementation | ✅ Complete |
| `src/nexusops/chatops/intent_router.py` | NLP-based intent parser | ✅ Complete |
| `src/nexusops/chatops/normalizer.py` | Message → NexusState converter | ✅ Complete |
| `src/nexusops/chatops/formatter.py` | State → Chat message formatter | ✅ Complete |
| `src/nexusops/chatops/approval_manager.py` | Approval gate with emoji/command support | ✅ Complete |
| `tests/chatops/test_intent_router.py` | Intent parsing unit tests | ✅ Complete |
| `tests/chatops/test_approval_manager.py` | Approval gate unit tests | ✅ Complete |
| `docs/CHATOPS_QUICKSTART.md` | Setup and testing guide | ✅ Complete |

#### Key Decisions
- **Discord vs Slack**: Start with Discord (simpler Gateway API), Slack in Phase 2
- **Intent Parsing**: Lightweight regex-based approach (upgrade to local LLM in future)
- **Approval Model**: Emoji reactions (✅/❌) + text commands (/approve, /reject)
- **Timeout**: 5-minute default approval window before auto-reject

#### Testing Strategy

```bash
# Run tests
pytest tests/chatops/ -v

# Check intent parsing
python -c "
import asyncio
from nexusops.chatops.intent_router import IntentRouter
r = IntentRouter()
print(asyncio.run(r.parse('Fix the nginx crash')))
"

# Verify Discord connection
python test_discord_connection.py
```

#### Success Criteria
- [ ] All unit tests pass (20+ tests)
- [ ] Discord bot connects and receives messages
- [ ] Intent parser achieves 90%+ accuracy on test inputs
- [ ] Approval gate correctly handles emoji/command/timeout cases
- [ ] Code coverage >80% for chatops module

---

### **Phase 2: Database & State Persistence (Weeks 3-4)**

#### Objectives
- Add PostgreSQL backend for incident tracking
- Implement audit trail with SHA256 hash chain
- Create Thread message history storage
- Support approval records with approver attribution

#### Deliverables

| File | Purpose |
|------|---------|
| `src/nexusops/chatops/db/models.py` | SQLAlchemy ORM models | 
| `src/nexusops/chatops/db/migrations.py` | Alembic migration scripts |
| `src/nexusops/chatops/audit.py` | SHA256 hash-chained audit log |
| `src/nexusops/chatops/context_manager.py` | Thread history & persistence (DB) |
| `tests/chatops/test_database.py` | Integration tests with PostgreSQL |

#### Schema Design

```sql
-- incidents table
CREATE TABLE incidents (
    incident_id VARCHAR(36) PRIMARY KEY,
    channel_id VARCHAR(255),
    thread_id VARCHAR(255),
    status VARCHAR(50),  -- detecting|proposed|approved|rejected|executed|resolved
    created_at TIMESTAMP,
    updated_at TIMESTAMP,
    metadata JSONB
);

-- thread_messages table
CREATE TABLE thread_messages (
    message_id VARCHAR(255) PRIMARY KEY,
    incident_id VARCHAR(36) REFERENCES incidents,
    author VARCHAR(100),
    platform VARCHAR(50),  -- discord|slack
    content TEXT,
    timestamp TIMESTAMP,
    reaction_count INT
);

-- approvals table
CREATE TABLE approvals (
    approval_id VARCHAR(36) PRIMARY KEY,
    incident_id VARCHAR(36) REFERENCES incidents,
    approver_user_id VARCHAR(255),
    approver_name VARCHAR(100),
    approval_type VARCHAR(50),  -- emoji|command|timeout
    approved_at TIMESTAMP,
    audit_hash VARCHAR(64),  -- SHA256 of previous
    metadata JSONB
);

-- audit_logs table (immutable, SHA256 chain)
CREATE TABLE audit_logs (
    audit_id VARCHAR(36) PRIMARY KEY,
    incident_id VARCHAR(36),
    action_type VARCHAR(50),  -- proposal|approval|execution|rejection
    actor VARCHAR(255),
    actor_name VARCHAR(100),
    timestamp TIMESTAMP,
    details JSONB,
    previous_hash VARCHAR(64),
    record_hash VARCHAR(64) UNIQUE
);
```

#### Docker Setup

```yaml
version: "3.8"
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_DB: nexusops
      POSTGRES_PASSWORD: changeme
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data

  nexusops:
    build: .
    environment:
      DATABASE_URL: postgresql://postgres:changeme@postgres:5432/nexusops
      DISCORD_TOKEN: ${DISCORD_TOKEN}
    depends_on:
      - postgres

volumes:
  postgres_data:
```

#### Success Criteria
- [ ] All tables created via migrations
- [ ] Incident state correctly persisted
- [ ] Audit trail hash chain unbroken
- [ ] Query approval history: `/audit-log inc-123`
- [ ] Integration tests pass with real PostgreSQL

---

### **Phase 3: LangGraph Integration (Weeks 5-6)**

#### Objectives
- Connect chat messages to existing LangGraph workflow
- Format agent outputs for chat display
- Inject approval gates at audit node
- Stream updates to chat in real-time

#### Deliverables

| File | Purpose |
|------|---------|
| `src/nexusops/chatops/orchestrator.py` | ChatOps orchestrator (main coordinator) |
| `src/nexusops/cli.py` | New `run-chatops` CLI command |
| `src/nexusops/chatops/plugins/` | Adapters for each LangGraph node |
| `tests/chatops/test_e2e_workflow.py` | End-to-end integration tests |

#### Integration Points

```python
# Existing graph (unchanged)
graph = build_graph()  # monitor → investigate → remediate → audit → execute

# New ChatOps adapter
orchestrator = ChatOpsOrchestrator(
    gateway=DiscordAdapter(token),
    graph=graph,
    context_manager=ContextManager(),
    approval_manager=ApprovalManager(),
)

# Message flow
user_message
    ↓ [intent_router]
    → QUERY_STATUS → monitor_node (30s sync) → format → send to chat
    → COMMAND_REMEDIATE → full graph execution
        ├─ monitor_node → post "Investigating..."
        ├─ investigate_node → post evidence
        ├─ remediate_plan_node → post proposal (BLOCKS for approval)
        ├─ [user reacts ✅]
        ├─ audit_node → post approval + hash
        ├─ execute_node → post results
        └─ completion → post summary
```

#### Orchestrator Architecture

```python
class ChatOpsOrchestrator:
    def __init__(self, gateway, graph, approval_manager, context_manager):
        self.gateway = gateway
        self.graph = graph
        self.approval_manager = approval_manager
        self.context_manager = context_manager
    
    async def start(self):
        """Main loop."""
        self.gateway.on_message(self.handle_message)
        self.gateway.on_reaction(self.handle_reaction)
        await self.gateway.connect()
    
    async def handle_message(self, msg: NormalizedMessage):
        """Route message to appropriate handler."""
        intent = await self.intent_router.parse(msg.content)
        
        if intent.intent_type == IntentType.QUERY_STATUS:
            result = await self.run_query(intent)
            await self.gateway.send_message(msg.channel_id, result)
        
        elif intent.intent_type.startswith("COMMAND_"):
            incident_id = self.context_manager.create_incident()
            await self.run_command(intent, incident_id, msg.channel_id)
    
    async def handle_reaction(self, reaction: MessageReaction):
        """Route emoji reaction to approval gate."""
        # Find incident from message_id (stored in context)
        incident_id = self.context_manager.get_incident_by_message(reaction.message_id)
        if not incident_id:
            return
        
        self.approval_manager.process_emoji_reaction(
            incident_id,
            reaction.emoji,
            reaction.user_id,
            reaction.user_name,
        )
```

#### Success Criteria
- [ ] Chat messages trigger LangGraph execution
- [ ] Agent outputs stream to chat in real-time
- [ ] Approval gate blocks at audit node
- [ ] Execution proceeds after emoji/command approval
- [ ] Audit trail captures full workflow
- [ ] E2E tests pass (incident detection → execution)

---

### **Phase 4: Audit Trail & Compliance (Weeks 7-8)**

#### Objectives
- Implement immutable audit trail with SHA256 hash chain
- Support compliance reporting (SOC2, PCI-DSS)
- Add context injection (TL;DR on channel join)
- Create audit log viewer CLI

#### Deliverables

| File | Purpose |
|------|---------|
| `src/nexusops/chatops/audit.py` | Enhanced audit logging with hash chain |
| `src/nexusops/cli.py` | New commands: `audit-log`, `compliance-report` |
| `src/nexusops/chatops/compliance.py` | Compliance report generator |
| `docs/COMPLIANCE_GUIDE.md` | SOC2/PCI-DSS documentation |

#### Audit Trail Example

```
record_1:
  action_type: proposal
  actor: monitor (bot)
  timestamp: 2026-04-23T12:00:05Z
  details: {proposal_text: "Scale to 1 replica", risk_level: "LOW"}
  previous_hash: (genesis)
  record_hash: sha256(genesis + proposal + monitor + ...)
  
record_2:
  action_type: approval
  actor: alice (user)
  timestamp: 2026-04-23T12:00:07Z
  details: {emoji: "✅", approval_method: "reaction"}
  previous_hash: <hash from record_1>
  record_hash: sha256(<hash_1> + approval + alice + ...)
  
record_3:
  action_type: execution
  actor: executor (bot)
  timestamp: 2026-04-23T12:00:10Z
  details: {command: "kubectl scale...", result: "success"}
  previous_hash: <hash from record_2>
  record_hash: sha256(<hash_2> + execution + executor + ...)
```

#### Compliance Report Format

```
NexusOps Compliance Report
Generated: 2026-04-23T12:00:00Z

Incident Summary:
├─ ID: inc-abc123
├─ Duration: 2 minutes
├─ Approvals: 1 (alice@company.com)
├─ Executions: 1 successful
└─ Audit Records: 5 (all verified)

Audit Trail Verification:
├─ Chain Integrity: ✅ PASSED
├─ All Records Signed: ✅ PASSED
├─ No Gaps: ✅ PASSED
└─ Immutability: ✅ PASSED (SHA256 hash chain unbroken)

Access Control:
├─ Approval Given By: alice (user id 12345)
├─ Approval Time: 2026-04-23T12:00:07Z
├─ Approver Role: on-call
└─ Permissions Verified: ✅ PASSED

Remediation Summary:
├─ Proposed By: NexusOps Monitor Agent
├─ Evidence Used: Terraform state, kubectl logs
├─ Actions Taken: kubectl scale deployment --replicas=1
├─ Rollback Available: ✅ YES
└─ Impact: Pod recovered, service restored
```

#### Context Injection

```python
@bot.event
async def on_member_join(member):
    """Inject TL;DR when user joins channel with active incident."""
    # Find active incidents in this channel
    active = context_manager.get_active_in_channel(member.guild.id)
    
    for incident_id in active:
        summary = await context_manager.get_thread_summary(incident_id)
        await member.send(summary)  # DM the member
```

#### Success Criteria
- [ ] SHA256 hash chain verified (no breaks)
- [ ] Every action attributed to user/bot with timestamp
- [ ] Compliance report generation works
- [ ] TL;DR auto-posted to new members
- [ ] Audit log queryable by date/incident/user
- [ ] All data exportable for compliance audits

---

### **Phase 5: Polish & Deployment (Beyond Week 8)**

#### Optional Enhancements

| Feature | Effort | Priority |
|---------|--------|----------|
| Slack adapter | 2w | High |
| Local LLM intent parsing | 1w | Medium |
| Analytics dashboard | 2w | Medium |
| Incident auto-escalation | 1w | Low |
| Webhook integrations (PagerDuty) | 1w | Low |
| Mattermost/Teams support | 2w | Low |

---

## Architecture Decision Record (ADR)

### ADR-1: Intent Parsing (Regex vs LLM)

**Decision**: Phase 1 uses keyword-based regex, Phase 3+ can upgrade to local LLM

**Rationale**:
- Regex is fast, deterministic, no API calls
- Can be debugged easily
- Good enough for 80% of cases (status, fix, approve)
- Local LLM (ollama/llama.cpp) for nuanced understanding later

**Tradeoffs**:
- ✅ Fast, reliable
- ❌ Can't handle complex/typo-laden input
- ❌ Requires keyword list maintenance

---

### ADR-2: Approval Model (Emoji + Text Commands)

**Decision**: Support both emoji reactions (✅/❌) AND text commands (/approve, /reject)

**Rationale**:
- Emoji fastest for quick approvals (one click)
- Text commands clearer for explicit rejection reasons
- Both visible in chat history for audit trail
- Platform-agnostic (Discord, Slack, Mattermost all support both)

---

### ADR-3: Database (PostgreSQL + SQLAlchemy)

**Decision**: PostgreSQL for production, SQLite for local testing

**Rationale**:
- JSONB support for flexible metadata storage
- ACID compliance for audit trail immutability
- Easy Docker deployment
- Established Kubernetes integration

---

### ADR-4: Audit Trail (SHA256 Hash Chain)

**Decision**: Each audit record includes SHA256 of previous record

**Rationale**:
- Immutable: tampering invalidates hash chain
- Simple implementation (no blockchain complexity)
- Satisfies SOC2/PCI-DSS requirements
- Verifiable via CLI: `nexusops verify-audit-trail inc-123`

---

## Success Metrics

### Operational Metrics

| Metric | Target | Baseline |
|--------|--------|----------|
| **MTTR** (Mean Time to Remediate) | <5 min | 15 min (manual) |
| **Approval Time** | <2 min | 5 min (Slack/email) |
| **Incident Resolution Rate** | 95%+ | 80% (manual) |
| **False Positive Rate** | <5% | 10% |

### Quality Metrics

| Metric | Target |
|--------|--------|
| **Code Coverage** | >80% |
| **Test Pass Rate** | 100% |
| **Audit Trail Integrity** | 100% (unbroken hash chain) |
| **Approval Attribution** | 100% (every action has actor) |

### Adoption Metrics

| Metric | Target |
|--------|--------|
| **Active Users** | 100% of on-call team |
| **Incident Approval Time** | <2 min (from proposal) |
| **User Satisfaction** | 4.5/5 stars |

---

## Risk Assessment

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|-----------|
| Discord API rate limits | Medium | High | Implement queue + backoff |
| Approval timeout race conditions | Low | Medium | Unit tests + integration tests |
| Audit trail DB corruption | Low | Critical | Regular backups + hash verification |
| Credential exposure in chat | Medium | Critical | Mask secrets in formatter + rotation |
| User abandonment (UX friction) | Medium | High | User testing + iterative improvements |

---

## File Structure Summary

```
NexusOps/
├── src/nexusops/chatops/              # ✅ Phase 1 complete
│   ├── __init__.py
│   ├── gateway.py
│   ├── intent_router.py
│   ├── normalizer.py
│   ├── formatter.py
│   ├── approval_manager.py
│   ├── context_manager.py
│   ├── platforms/
│   │   ├── __init__.py
│   │   ├── discord_adapter.py        # ✅ Full implementation
│   │   └── slack_adapter.py          # Placeholder
│   └── db/
│       ├── __init__.py
│       ├── models.py                 # ✅ Schema defined
│       └── migrations.py             # TODO: Phase 2
├── docs/
│   ├── CHATOPS_ARCHITECTURE.md       # ✅ Complete
│   ├── CHATOPS_QUICKSTART.md         # ✅ Complete
│   └── COMPLIANCE_GUIDE.md           # TODO: Phase 4
├── tests/chatops/
│   ├── __init__.py
│   ├── test_intent_router.py         # ✅ Complete (15 tests)
│   ├── test_approval_manager.py      # ✅ Complete (18 tests)
│   ├── test_discord_adapter.py       # TODO: Phase 1.5
│   ├── test_database.py              # TODO: Phase 2
│   └── test_e2e_workflow.py          # TODO: Phase 3
└── pyproject.toml                    # ✅ Updated with deps
```

---

## Getting Started

### Immediate Next Steps

1. **Verify Phase 1 setup**:
   ```bash
   # Install dependencies
   pip install -e ".[chatops]"
   
   # Run unit tests
   pytest tests/chatops/ -v
   
   # Expected: 33 tests pass
   ```

2. **Create Discord bot**:
   - Follow docs/CHATOPS_QUICKSTART.md
   - Get bot token, channel ID
   - Test connection with `test_discord_connection.py`

3. **Test intent router**:
   ```bash
   python -c "
   import asyncio
   from nexusops.chatops.intent_router import IntentRouter
   router = IntentRouter()
   result = asyncio.run(router.parse('Fix the nginx crash'))
   print(result)
   "
   ```

4. **Review architecture**:
   - Read docs/CHATOPS_ARCHITECTURE.md (complete)
   - Understand phases 2-5 for planning

### Phase 2 Planning (Database)

1. Set up PostgreSQL locally or via Docker
2. Implement SQLAlchemy migrations
3. Add database layer to context_manager
4. Write integration tests with real DB

---

## References

- **Full Architecture**: [docs/CHATOPS_ARCHITECTURE.md](./CHATOPS_ARCHITECTURE.md)
- **Quick Start**: [docs/CHATOPS_QUICKSTART.md](./CHATOPS_QUICKSTART.md)
- **Discord.py Docs**: https://discordpy.readthedocs.io/
- **Slack SDK Docs**: https://slack.dev/python-slack-sdk/

---

**Last Updated**: 2026-04-23  
**Status**: Phase 1 ✅ Complete, Phase 2 🚧 In Planning
