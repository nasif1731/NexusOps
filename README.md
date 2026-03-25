# NexusOps

**Autonomous SRE orchestration platform** combining LangGraph stateful workflows, MCP-grounded investigation, CrewAI specialist agents, and compliance-audited remediation on Kubernetes.

> 🎯 **Mission**: Demonstrate predictive incident response where agents correlate live infrastructure signals, propose reversible fixes, and execute under governance approval.

---

## Table of Contents

- [Quick Start](#quick-start)
- [Architecture](#architecture)
- [Features](#features)
- [Setup & Configuration](#setup--configuration)
- [Running Scenarios](#running-scenarios)
- [Governance & Audit](#governance--audit)
- [Failure Scenarios](#failure-scenarios)
- [Troubleshooting](#troubleshooting)
- [Development](#development)

---

## Quick Start

### Prerequisites
- Python 3.11+
- Docker Desktop (for `kind` cluster)
- kubectl
- PowerShell (Windows) or Bash (macOS/Linux)

### Installation

```powershell
# Install dependencies
cd NexusOps
python -m pip install -e ".[dev]"

# Run preflight checks (kind, docker, terraform)
.\scripts\preflight.ps1
```

### Run Demo (Mock Mode - No API Key)

```powershell
$env:NEXUSOPS_MOCK_LLM = "true"
nexusops run-demo
```

**Expected Output**: Incident detected → scaled to 1 replica → audit trail recorded ✅

### Run Demo (Real LLM - Groq Free Tier)

```powershell
# Get free API key from https://console.groq.com
$env:OPENAI_API_KEY = "gsk_your_key_here"
$env:OPENAI_BASE_URL = "https://api.groq.com/openai/v1"
$env:OPENAI_MODEL = "llama-3.3-70b-versatile"
$env:NEXUSOPS_MOCK_LLM = "false"

nexusops run-demo
```

**Expected Output**: Full workflow with real LLM reasoning, governance approval, kubectl execution ✅

---

## Architecture

### Workflow Diagram

```
┌──────────────────────────────────────────────────────────────┐
│                     NexusOps Workflow                        │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│  Kubernetes Telemetry (monitoring signal)                  │
│       ↓                                                      │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ Supervisor (LangGraph Router)                        │  │
│  │ Decision: route = continue/escalate                 │  │
│  └────────┬─────────────────────────────────────────────┘  │
│           ↓                                                  │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ Monitor                                              │  │
│  │ • Fetch deployment status from kubectl             │  │
│  │ • Detect: replicas = 0 → ALERT                     │  │
│  └────────┬─────────────────────────────────────────────┘  │
│           ↓                                                  │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ Investigate (MCP Evidence Gathering)                │  │
│  │ • Terraform: provider/module context via MCP       │  │
│  │ • Docker: container topology via MCP               │  │
│  │ • Fallback: docker ps / kubectl CLI                │  │
│  └────────┬─────────────────────────────────────────────┘  │
│           ↓                                                  │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ Remediator (CrewAI Agent)                           │  │
│  │ • Real LLM (Groq / OpenAI) analyzes evidence       │  │
│  │ • Proposes: kubectl scale --replicas=1             │  │
│  │ • Generates TaskCard (evidence + actions)          │  │
│  └────────┬─────────────────────────────────────────────┘  │
│           ↓                                                  │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ Auditor (CrewAI Agent - Governance Gate)           │  │
│  │ • Real LLM validates 6 controls:                   │  │
│  │   ✓ Least privilege scope                          │  │
│  │   ✓ Reversibility (can undo)                       │  │
│  │   ✓ Blast radius containment                       │  │
│  │   ✓ Secret exposure check                          │  │
│  │   ✓ TLS/encryption status                          │  │
│  │   ✓ Audit trail completeness                       │  │
│  │ • Decision: approved / rejected                     │  │
│  └────────┬─────────────────────────────────────────────┘  │
│           ↓                                                  │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ Execute (Conditional)                              │  │
│  │ • If approved: kubectl scale deployment            │  │
│  │ • If rejected: escalate to human review            │  │
│  │ • Record execution to audit log (hash chain)       │  │
│  └────────┬─────────────────────────────────────────────┘  │
│           ↓                                                  │
│  ✅ Remediation Complete & Audited                         │
│     Incident Status: "remediated"                           │
│     Audit Trail: Hash-chained (SHA256)                     │
│                                                              │
└──────────────────────────────────────────────────────────────┘

Technology Stack:
  • LangGraph v0.2.0+ — Stateful workflow orchestration
  • CrewAI v0.80.0+ — Multi-agent role-based execution  
  • Groq API — Llama 3.3 70B (free tier, no credits required)
  • MCP — Model Context Protocol for live infrastructure
  • FastAPI — HTTP Auditor service (A2A distributed model)
  • kind/kubectl — Live Kubernetes cluster (local or cloud)
```

### Component Overview

| Component | Responsibility | Tech |
|-----------|----------------|------|
| **Supervisor** | Routes incident based on telemetry | LangGraph conditional_node |
| **Monitor** | Detects Kubernetes unhealthiness | kubectl queries + heuristics |
| **Investigate** | Gathers live infrastructure context | MCP (Terraform, Docker) + fallback CLI |
| **Remediator** | Generates remediation proposal | CrewAI Agent + LLM reasoning |
| **Auditor** | Validates governance controls | CrewAI Agent + LLM review |
| **Executor** | Runs approved commands | kubectl / terraform CLI |
| **Audit Log** | Compliance trail (immutable) | JSONL + SHA256 hash chain |

---

## Features

### ✅ Autonomous Incident Response
- Real-time Kubernetes monitoring (deployment replicas, pod status)
- Automatic detection and alerting on failures
- Multi-step agent reasoning with live LLM integration
- Remediation proposal and execution under governance approval

### ✅ MCP-Grounded Investigation
- **Live Terraform data**: Provider details, module context (no stale databases)
- **Live Docker data**: Container topology, image details
- **Kubernetes API**: Real pod/deployment state via kubectl
- **Graceful fallback**: CLI (`docker ps`, `kubectl`) when MCP unavailable
- Evidence gathered and included in audit trail

### ✅ Compliance & Governance
- **Hash-chained audit log** (`var/audit_log.jsonl`)
  - Format: `sha256(prev_hash + canonical(entry))`
  - Enables compliance verification (PCI-DSS, SOC2, HIPAA)
  - Immutable incident tracking with full correlation IDs
- **Auditor approval gate** before remediation execution
- **6-point governance check**:
  1. Least privilege (scope limitation)
  2. Reversibility (undo potential)
  3. Blast radius (impact containment)
  4. Secret exposure (credential safety)
  5. TLS/encryption (security preservation)
  6. Audit trail (completeness validation)

### ✅ Distributed A2A (Agent-to-Agent)
- HTTP service on `http://127.0.0.1:8765` (fully configurable)
- Service discovery endpoint: `GET /.well-known/agent.json`
- Inter-agent TaskCard exchange via `POST /tasks`
- Enables multi-agent governance across services

### ✅ Tested & Validated
- ✅ Mock mode (deterministic, no API keys)
- ✅ Real LLM integration (Groq, OpenAI)
- ✅ Kubernetes live cluster (kind, Docker Desktop)
- ✅ Replica scaling scenarios (0→1, 1→2, etc.)
- ✅ ConfigMap deletion failure injection
- ✅ Audit trail hash chain integrity (20+ entries)
- ✅ HTTP Auditor service discovery & communication

---

## Setup & Configuration

### Environment Variables

Create `.env` at project root:

```bash
# === LLM Configuration ===
# For Groq (free, recommended):
OPENAI_API_KEY=gsk_your_groq_key_here
OPENAI_BASE_URL=https://api.groq.com/openai/v1
OPENAI_MODEL=llama-3.3-70b-versatile

# Or for OpenAI:
# OPENAI_API_KEY=sk_your_openai_key
# OPENAI_BASE_URL=https://api.openai.com/v1
# OPENAI_MODEL=gpt-4-turbo

# Override to use deterministic mock (no key required):
NEXUSOPS_MOCK_LLM=false

# === Governance & Audit ===
# URL of HTTP Auditor service (optional, defaults to in-process):
NEXUSOPS_AUDITOR_URL=http://127.0.0.1:8765

# === Kubernetes ===
# Namespace for deployments:
NEXUSOPS_NAMESPACE=default

# kubeconfig path (auto-detected if not set):
NEXUSOPS_KUBECONFIG=~/.kube/config
```

### Get Free Groq API Key

1. Visit [console.groq.com](https://console.groq.com)
2. Sign up or log in
3. Navigate to **API Keys**
4. Generate new key: `gsk_...`
5. Use in `.env` or export: `$env:OPENAI_API_KEY = "gsk_..."`

### MCP Configuration

Edit [`mcp_config.json`](mcp_config.json) to enable/disable evidence sources:

```json
{
  "mcpServers": {
    "terraform": {
      "command": "npx",
      "args": ["@modelcontextprotocol/server-terraform"],
      "disabled": false
    },
    "docker": {
      "command": "npx",
      "args": ["@modelcontextprotocol/server-docker"],
      "disabled": false
    }
  }
}
```

---

## Running Scenarios

### Scenario 1: Basic Flow (Healthy Monitoring)

```powershell
$env:NEXUSOPS_MOCK_LLM = "false"
nexusops run-demo
```

**Output**: Incident detected with demo telemetry → post-check validates deployment health ✅

### Scenario 2: Replicas Scaled to Zero (Failure Injection)

```powershell
# Step 1: Verify baseline
kubectl get deployment nexusops-nginx -n default
# Expected: 1 ready replica

# Step 2: Inject failure
kubectl scale deployment nexusops-nginx --replicas=0 -n default

# Step 3: Run remediation
$env:NEXUSOPS_AUDITOR_URL = "http://127.0.0.1:8765"
$env:NEXUSOPS_MOCK_LLM = "false"
nexusops run-demo

# Step 4: Verify remediation
kubectl get deployment nexusops-nginx -n default
# Expected: 1 ready replica (remediated)

# Step 5: Check audit trail
tail -1 var/audit_log.jsonl
# Expected: execute_ok entry with rc=0
```

**Expected Behavior**: 
- Monitor detects replicas=0 → ALERT
- Remediator proposes: `kubectl scale --replicas=1`
- Auditor approves (all 6 controls pass)
- Execute scales deployment back up
- Post-check: `ready_replicas/spec: 1/1` ✅

### Scenario 3: ConfigMap Deletion (Advanced)

See detailed walkthrough in [`docs/demo.md`](docs/demo.md#configmap-deletion-scenario).

```powershell
# Scale to 2 replicas first (healthy baseline)
kubectl scale deployment nexusops-nginx --replicas=2 -n default

# Delete ConfigMap
kubectl delete configmap nexusops-nginx-config -n default

# Run demo
nexusops run-demo

# Observe: deployment drops to 0 replicas → Monitor alerts
# Remediator proposes: kubectl scale --replicas=1 (remediate symptom)
# Note: ConfigMap not auto-recreated (current scope limitation)
```

---

## Governance & Audit

### Audit Log Format

Each execution appends one JSON line to `var/audit_log.jsonl`:

```json
{
  "hash": "2b984ca0a4854f74490ab1f52e51d9aece64a0ce917979c22bf1eb68d0914de3",
  "prev_hash": "68c3be543530042faa88d7ecacc8c23a127eb2a6863c02f972fae88043303619",
  "entry": {
    "step": "execute_ok",
    "incident_id": "265ef59d-9377-4d6d-8fc2-bff7b074b1d5",
    "params": ["scale", "deployment/nexusops-nginx", "--replicas=1", "-n", "default"],
    "post_check": "ready_replicas/spec: 1/1"
  }
}
```

### Verify Audit Chain Integrity

```powershell
python -c "
import json
prev_hash = None
count = 0
with open('var/audit_log.jsonl') as f:
    for line in f:
        record = json.loads(line)
        if record.get('prev_hash') != prev_hash:
            print(f'❌ CHAIN BROKEN at entry {count}')
            break
        prev_hash = record['hash']
        count += 1
print(f'✅ Chain valid. Total entries: {count}')
"
```

### Auditor Decision Criteria

Before executing any remediation, the **Auditor agent** verifies:

| Control | Requirement |
|---------|-------------|
| **Least Privilege** | Action scope limited to necessary resource (e.g., single deployment) |
| **Reversibility** | Action can be undone (e.g., scaling is reversible) |
| **Blast Radius** | Impact contained; no cross-workload side effects |
| **Secret Exposure** | No credentials, API keys, or tokens exposed in logs |
| **TLS/Encryption** | Action doesn't disable security controls |
| **Audit Trail** | All decisions logged with incident_id correlation |

---

## Failure Scenarios

### ✅ Scenario 1: Scaled-to-Zero (TESTED)

**Inject**: `kubectl scale deployment nexusops-nginx --replicas=0`

**Detection**: Monitor alerts on `replicas=0`

**Remediation**: Scale back to 1 replica

**Status**: ✅ Working end-to-end (replica scaling detected and fixed)

### ⏳ Scenario 2: Multiple Replica Chaos (READY)

**Inject**: Scale 1→2→0 in sequence

**Expected**: Stable scaling detection and recovery

**To Run**:
```powershell
kubectl scale deployment nexusops-nginx --replicas=2 -n default
kubectl scale deployment nexusops-nginx --replicas=0 -n default
nexusops run-demo
```

### ⏳ Scenario 3: Node Pressure (PLANNED)

**Inject**: Cordon control-plane node

**Expected**: Pod rescheduling detection (pending pods alert)

**Future**: Auto-uncordon detection + remediation

### ⏳ Scenario 4: Resource Quota Hit (PLANNED)

**Inject**: Create namespace with strict quota

**Expected**: Quota exhaustion detection in MCP evidence

**Future**: Quota increase or pod eviction proposal

---

## Troubleshooting

### Issue: `kind: The term 'kind' is not recognized`

**Cause**: `kind` binary not in PATH

**Fix**:
```powershell
.\scripts\preflight.ps1
# Downloads kind v0.23.0 to ~/bin and adds to PATH
```

### Issue: `Cannot connect to Docker daemon`

**Cause**: Docker Desktop not running

**Fix**:
```powershell
# Start Docker Desktop, then verify:
docker ps
# Should list containers without error
```

### Issue: `ImportError: cannot import name 'auditor_decision_from_crew'`

**Cause**: Circular imports in graph/nodes.py (old version)

**Fix**:
```powershell
python -m pip install -e ".[dev]" --force-reinstall
```

### Issue: Groq API key rejected / rate limited

**Cause**: Invalid key or quota exhausted

**Fix**:
```powershell
# Regenerate key from console.groq.com
# Free tier: 30 calls/minute
$env:OPENAI_API_KEY = "gsk_new_key_here"
nexusops run-demo
```

### Issue: Audit log hash chain mismatch

**Cause**: Concurrent writes corrupting JSONL

**Fix**: Chain is append-only. Run in serial:
```powershell
# Verify last entry is valid
python -c "import json; print(json.loads(open('var/audit_log.jsonl').readlines()[-1]))"
```

### Issue: HTTP Auditor not responding

**Cause**: Service not running

**Fix**:
```powershell
# Start in separate terminal:
uvicorn nexusops.a2a.server_auditor:app --host 127.0.0.1 --port 8765

# Verify:
curl http://127.0.0.1:8765/.well-known/agent.json
```

---

## Development

### Project Structure

```
NexusOps/
├── src/nexusops/
│   ├── __main__.py              # CLI entry: nexusops run-demo
│   ├── config.py                # Settings & environment parsing
│   ├── audit_log.py             # Hash-chained JSONL writer
│   ├── graph/
│   │   ├── build.py             # LangGraph construction + checkpointer
│   │   ├── nodes.py             # Node implementations (6 steps)
│   │   └── state.py             # Pydantic state definition
│   ├── crew/
│   │   ├── agents.py            # Remediator & Auditor agent definitions
│   │   └── runner.py            # CrewAI task + tool execution
│   ├── a2a/
│   │   ├── server_auditor.py    # FastAPI HTTP service (8765)
│   │   └── schemas.py           # TaskCard & agent discovery schemas
│   └── tools/
│       ├── kubectl.py           # Kubernetes command wrapper
│       ├── mcp_client.py        # MCP stdio client (async)
│       └── __init__.py
├── infra/
│   ├── main.tf                  # Terraform: kind cluster + nginx deployment
│   └── *.tfstate                # Cluster state
├── a2a/
│   ├── auditor.agent.json       # Agent metadata for discovery
│   └── remediator.agent.json    # (Future multi-agent setup)
├── scripts/
│   ├── preflight.ps1            # Check/install: kind, docker, terraform
│   └── kube_context.ps1         # Initialize kubeconfig
├── docs/
│   └── demo.md                  # Detailed scenario walkthroughs
├── examples/
│   └── task_card.example.json   # Sample TaskCard structure
└── var/
    └── audit_log.jsonl          # Immutable audit trail (hash-chained)
```

### Running Tests

```powershell
# Install test dependencies
python -m pip install pytest pytest-asyncio

# Run unit tests
pytest src/nexusops/tests/ -v

# Run with coverage
pytest src/nexusops/tests/ --cov=src/nexusops
```

### Adding New Agents

Edit [`src/nexusops/crew/agents.py`](src/nexusops/crew/agents.py):

1. Define agent role & goal (Remediator, Compliance Monitor, etc.)
2. Add LLM tools (kubectl, terraform, etc.)
3. Integrate into graph via new node in [`src/nexusops/graph/nodes.py`](src/nexusops/graph/nodes.py)

### MCP Server Development

Swap MCP servers in [`mcp_config.json`](mcp_config.json):

```json
{
  "mcpServers": {
    "my-custom-server": {
      "command": "python",
      "args": ["-m", "my_mcp_server"]
    }
  }
}
```

Implement MCP resource/tool protocol per [modelcontextprotocol.io](https://modelcontextprotocol.io).

---

## License

MIT

---

## Next Steps

- **Test more scenarios**: Node pressure, resource quotas
- **Extend agents**: Cost optimizer, security auditor
- **Cloud deployment**: EKS, GKE instead of local kind
- **Webhook integration**: Human approval flows
- **Telemetry**: Prometheus metrics + OpenTelemetry traces

**Questions?** See [`docs/demo.md`](docs/demo.md) for detailed scenarios or review component code in [`src/nexusops/graph/`](src/nexusops/graph/) and [`src/nexusops/crew/`](src/nexusops/crew/).
