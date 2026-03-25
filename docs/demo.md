# NexusOps demo runbook

## Prerequisites

- Docker Desktop, `kind`, `kubectl`, `terraform`, Node.js (`npx` for MCP servers)
- Python 3.11+ and `pip install -e ".[dev]"` from the repo root
- Optional: `OPENAI_API_KEY` for real CrewAI LLM calls; otherwise use `NEXUSOPS_MOCK_LLM=true`

Run `.\scripts\preflight.ps1` to sanity-check tools.

## 1. Stand up the sacrificial cluster

```powershell
cd infra
terraform init
terraform apply
```

Point `kubectl` at the cluster (context is usually `kind-nexusops`):

```powershell
cd ..
.\scripts\kube_context.ps1
kubectl get pods -n default
```

## 2. Inject failure (recording beat #1)

Scale the deployment to zero or remove the ConfigMap:

```powershell
kubectl scale deployment nexusops-nginx --replicas=0 -n default
# or
kubectl delete configmap nexusops-nginx-config -n default
```

## 3. Run the agent chain

Mock / no-key mode:

```powershell
$env:NEXUSOPS_MOCK_LLM = "true"
nexusops run-demo
```

With a real model (Remediator + Auditor use OpenAI-compatible APIs):

```powershell
$env:OPENAI_API_KEY = "sk-..."
$env:NEXUSOPS_MOCK_LLM = "false"
nexusops run-demo
```

Expected narrative in logs: Supervisor routes work → Monitor flags issue → **investigate** calls MCP (Terraform + Docker stdio servers) → Remediator builds **Task Card** → **Auditor** approves or rejects → `kubectl` runs if approved.

## 4. Optional: A2A HTTP Auditor

Terminal A:

```powershell
uvicorn nexusops.a2a.server_auditor:app --host 127.0.0.1 --port 8765
```

Terminal B:

```powershell
$env:NEXUSOPS_AUDITOR_URL = "http://127.0.0.1:8765"
nexusops run-demo
```

Discover Agent Card:

```powershell
curl http://127.0.0.1:8765/.well-known/agent.json
```

## 5. Audit trail

Append-only hash-chained JSONL: `var/audit_log.jsonl` (created on first run).

## 6. Screen recording checklist

1. Show `terraform apply` creating kind + nginx.
2. Show deliberate failure (`kubectl scale … --replicas=0`).
3. Run `nexusops run-demo`; highlight MCP subprocess output (Terraform Registry + Docker).
4. Show Auditor decision JSON in CLI output.
5. Show `kubectl get pods` returning Running after remediation.
