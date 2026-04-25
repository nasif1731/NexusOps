# NexusOps - Verification & Testing Guide

## Quick Health Check (2 minutes)

### If Running Docker Compose:

```bash
# 1. Check all services are running
./scripts/deploy-docker.sh status

# Expected output:
# CONTAINER ID   IMAGE           STATUS
# xxxxx          nexusops        Up X seconds
# xxxxx          postgres        Up X seconds
# xxxxx          redis           Up X seconds

# 2. Test connectivity
./scripts/deploy-docker.sh test

# Expected output:
# ✓ PostgreSQL accessible
# ✓ Redis accessible
# ✓ NexusOps accessible at http://localhost:8000
```

### If Running Kubernetes:

```bash
# 1. Check pods are running
kubectl get pods -n nexusops

# Expected output:
# NAME                                      READY   STATUS    RESTARTS
# nexusops-orchestrator-xxxxx               1/1     Running   0
# postgres-0                                1/1     Running   0

# 2. Check services are available
kubectl get services -n nexusops

# Expected output:
# NAME       TYPE        CLUSTER-IP      PORT(S)
# nexusops   ClusterIP   10.96.xxx.xxx   80/TCP
# postgres   ClusterIP   10.96.xxx.xxx   5432/TCP
```

---

## Detailed Testing (5-10 minutes)

### 1. ✅ Docker/Kubernetes Status

```bash
# Docker Compose
docker-compose ps

# Kubernetes
kubectl get all -n nexusops

# Look for:
# ✓ All pods in "Running" state
# ✓ All services showing CLUSTER-IP
# ✓ No "Pending", "CrashLoopBackOff", or "Error" states
```

### 2. ✅ Database Connection

```bash
# Docker Compose
./scripts/deploy-docker.sh shell

# Kubernetes
kubectl exec -it -n nexusops postgres-0 -- psql -U nexusops -d nexusops

# In PostgreSQL shell, run:
SELECT version();
SELECT COUNT(*) FROM nexusops.incidents;
SELECT COUNT(*) FROM audit.logs;

# Expected: All queries return results without errors
# Then exit: \q
```

### 3. ✅ PostgreSQL Health

```bash
# Docker Compose
docker-compose exec postgres pg_isready

# Kubernetes
kubectl exec -it -n nexusops postgres-0 -- pg_isready -U nexusops

# Expected output:
# postgres is accepting connections
```

### 4. ✅ Redis Health (Docker Compose only)

```bash
docker-compose exec redis redis-cli ping

# Expected output:
# PONG
```

### 5. ✅ Application Logs

```bash
# Docker Compose
./scripts/deploy-docker.sh logs nexusops

# Kubernetes
kubectl logs -n nexusops -l app=nexusops -c orchestrator

# Look for:
# ✓ "Starting NexusCommander..."
# ✓ "Discord bot ready"
# ✓ No error messages
# ✓ Normal log entries appearing
```

### 6. ✅ Discord Bot Connection

Check the logs for this message:

```
INFO:nexusops.chatops.platforms.discord_adapter:Discord bot ready as NexusCommander#0971
```

If you see this, Discord connection is working! ✅

### 7. ✅ Health Check Endpoint

```bash
# Docker Compose
curl -s http://localhost:8000/health | jq .

# Kubernetes (after port-forward)
kubectl port-forward -n nexusops svc/nexusops 8000:80 &
curl -s http://localhost:8000/health | jq .

# Expected output: HTTP 200 with health status
```

---

## Complete Verification Test (15 minutes)

Run this complete test sequence:

### **Step 1: Verify Services Running**

```bash
echo "=== Step 1: Checking Services ==="

# Docker Compose
if command -v docker-compose &> /dev/null; then
    echo "Containers:"
    docker-compose ps
    echo ""
fi

# Kubernetes
if command -v kubectl &> /dev/null; then
    echo "Pods:"
    kubectl get pods -n nexusops
    echo ""
fi
```

### **Step 2: Verify Database**

```bash
echo "=== Step 2: Testing Database ==="

# Docker Compose
docker-compose exec -T postgres psql -U nexusops -d nexusops \
    -c "SELECT 'Database OK' as status;" 2>/dev/null && \
    echo "✓ PostgreSQL responding" || \
    echo "✗ PostgreSQL not responding"

# Count records
docker-compose exec -T postgres psql -U nexusops -d nexusops \
    -c "SELECT COUNT(*) as incidents FROM nexusops.incidents;" 2>/dev/null

echo ""
```

### **Step 3: Verify Application**

```bash
echo "=== Step 3: Checking Application Logs ==="

# Look for Discord connection
docker-compose logs nexusops 2>/dev/null | grep -i "discord bot ready" && \
    echo "✓ Discord connected" || \
    echo "✗ Discord not connected yet"

echo ""
```

### **Step 4: Test Incident Trigger (Demo)**

```bash
echo "=== Step 4: Triggering Test Incident ==="
echo "Running: python test_demo_simple.py"
python test_demo_simple.py

# This will:
# 1. Connect to Discord
# 2. Create incident
# 3. Send alert to Discord
# 4. Run workflow
# 5. Send investigation results
# 6. Show results

echo ""
echo "Check your Discord channel for messages!"
```

---

## What Should You See?

### ✅ **If Everything Works**

#### Logs Should Show:
```
INFO:nexusops.chatops.orchestrator:🚀 Starting NexusCommander...
INFO:nexusops.chatops.platforms.discord_adapter:Discord bot ready as NexusCommander#0971
INFO:__main__:✅ Started!
INFO:nexusops.chatops.orchestrator:📞 Incident triggered: inc-xxxxx
INFO:nexusops.chatops.platforms.discord_adapter:Sent message 14972xxxxx to channel 14969xxxxx
INFO:__main__:✅ Incident triggered: inc-xxxxx
INFO:nexusops.chatops.orchestrator:▶️ Starting workflow for inc-xxxxx
INFO:nexusops.chatops.orchestrator:📋 Step: supervisor
INFO:nexusops.chatops.orchestrator:📋 Step: monitor
INFO:nexusops.chatops.orchestrator:📋 Step: investigate
```

#### Discord Channel Should Show:
1. **Alert Message** - Red 🔴 emoji with incident details
2. **Investigation Results** - 📋 with findings
3. **Remediation Proposal** - 💡 with actions and risk level
4. **Approval Request** - Waiting for emoji reaction

#### Database Should Have:
```sql
SELECT COUNT(*) FROM nexusops.incidents;
-- Returns: 1+

SELECT COUNT(*) FROM nexusops.thread_messages;
-- Returns: 3+ (alert, investigation, proposal)

SELECT COUNT(*) FROM audit.logs;
-- Returns: 5+
```

### ❌ **If Something's Wrong**

| Symptom | Check | Fix |
|---------|-------|-----|
| Services won't start | `docker-compose ps` or `kubectl get pods` | Check logs, verify .env file |
| Can't connect to database | `docker-compose exec postgres pg_isready` | Check credentials in .env |
| Discord not connecting | Check logs for "Discord bot" | Verify DISCORD_TOKEN and intents |
| No messages in Discord | Check bot permissions | Bot needs "Send Messages" permission |
| Workflow crashes | Check logs for errors | View full logs and error message |

---

## Diagnostic Commands

### **Show Everything Status**

```bash
# All-in-one status check
cat << 'EOF' > /tmp/check_nexusops.sh
#!/bin/bash
echo "=== NexusOps Health Check ==="
echo ""
echo "1. Services Status:"
docker-compose ps || kubectl get pods -n nexusops
echo ""
echo "2. Database Connection:"
docker-compose exec -T postgres pg_isready 2>/dev/null || \
  kubectl exec -it -n nexusops postgres-0 -- pg_isready 2>/dev/null
echo ""
echo "3. Recent Logs:"
docker-compose logs --tail=10 nexusops 2>/dev/null || \
  kubectl logs -n nexusops -l app=nexusops --tail=10 2>/dev/null
echo ""
echo "4. Incidents in Database:"
docker-compose exec -T postgres psql -U nexusops -d nexusops \
  -c "SELECT COUNT(*) FROM nexusops.incidents;" 2>/dev/null || \
  kubectl exec -it -n nexusops postgres-0 -- \
  psql -U nexusops -d nexusops -c "SELECT COUNT(*) FROM nexusops.incidents;" 2>/dev/null
EOF

bash /tmp/check_nexusops.sh
```

### **Monitor Logs in Real-Time**

```bash
# Docker Compose
./scripts/deploy-docker.sh logs nexusops -f

# Kubernetes
kubectl logs -n nexusops -l app=nexusops -c orchestrator -f
```

### **Check Resource Usage**

```bash
# Docker Compose
docker stats

# Kubernetes
kubectl top pods -n nexusops
```

### **Verify Disk Space**

```bash
# Docker Compose
docker volume ls
df -h

# Kubernetes
kubectl get pvc -n nexusops
```

---

## Test Incident Response End-to-End

### **Automatic Test** (No user interaction needed)

```bash
# Terminal 1: Start services
./scripts/deploy-docker.sh up development

# Wait for "Discord bot ready" message

# Terminal 2: Run test incident
python test_demo_simple.py
```

**What happens:**
1. ✅ Connection to Discord established
2. ✅ Alert message sent to Discord
3. ✅ Investigation runs
4. ✅ Proposal sent to Discord
5. ✅ Approval request sent (auto-approved in demo)
6. ✅ Remediation executed
7. ✅ Resolution sent to Discord

**Success**: You see 4+ messages in Discord channel ✅

### **Manual Test** (Interactive approval)

```bash
# Terminal 1: Start services
./scripts/deploy-docker.sh up development

# Wait for "Discord bot ready"

# Terminal 2: Trigger incident
python -c "
import asyncio
from src.nexusops.chatops.orchestrator import NexusCommander
from src.nexusops.chatops.db.config import get_engine

token = 'YOUR_DISCORD_TOKEN'  # Set in .env
channel_id = YOUR_CHANNEL_ID  # Set in .env

async def test():
    commander = NexusCommander(discord_token=token, channel_id=channel_id)
    await commander.start()
    await asyncio.sleep(2)
    
    incident = await commander.trigger_incident({
        'type': 'deployment_unhealthy',
        'severity': 'high',
        'summary': 'Manual test incident',
    })
    print(f'Incident: {incident}')
    
    await asyncio.sleep(30)  # Wait for workflow
    await commander.stop()

asyncio.run(test())
"
```

**Then**: React with ✅ or ❌ to approval message in Discord

---

## Expected Outputs

### **Docker Compose `up`**

```
Creating nexusops-postgres ... done
Creating nexusops-redis    ... done
Creating nexusops-orchestrator ... done

nexusops-postgres       | LOG:  database system is ready to accept connections
nexusops-redis          | * Ready to accept connections
nexusops-orchestrator   | INFO:nexusops.chatops.orchestrator:🚀 Starting NexusCommander...
nexusops-orchestrator   | INFO:nexusops.chatops.platforms.discord_adapter:Discord bot ready as NexusCommander#0971
```

### **Kubernetes Deploy**

```
namespace/nexusops created
configmap/nexusops-config created
secret/nexusops-secrets created
...
deployment.apps/nexusops-orchestrator created
statefulset.apps/postgres created
...
statefulset.apps/postgres condition met
deployment.apps/nexusops-orchestrator condition met
✓ All services deployed
```

### **Test Demo Run**

```
INFO:__main__:Initializing database...
INFO:__main__:✅ Database ready
INFO:nexusops.chatops.orchestrator:🚀 Starting NexusCommander...
INFO:nexusops.chatops.platforms.discord_adapter:Discord bot ready as NexusCommander#0971
INFO:nexusops.chatops.orchestrator:📞 Incident triggered: inc-xxxxx
INFO:nexusops.chatops.platforms.discord_adapter:Sent message 14972xxxxx
INFO:__main__:✅ Incident triggered
INFO:nexusops.chatops.orchestrator:▶️ Starting workflow
INFO:nexusops.chatops.orchestrator:📋 Step: supervisor
INFO:nexusops.chatops.orchestrator:📋 Step: monitor
INFO:nexusops.chatops.orchestrator:📋 Step: investigate
INFO:nexusops.chatops.orchestrator:📋 Step: remediate_plan
INFO:nexusops.chatops.orchestrator:📋 Step: audit
```

---

## Common Issues & Quick Fixes

### **"Discord bot not ready"**

```bash
# Check Discord token
echo $DISCORD_TOKEN

# Verify token is set in .env
grep DISCORD_TOKEN .env

# Check bot has intents enabled:
# - message_content ✓
# - reactions ✓
# - dm_messages ✓
```

### **"Database connection refused"**

```bash
# Wait 10 seconds for PostgreSQL to start
sleep 10
./scripts/deploy-docker.sh test

# If still failing:
docker-compose logs postgres
```

### **"No messages in Discord"**

```bash
# Verify channel ID
echo $DISCORD_CHANNEL_ID

# Verify bot has permissions:
# - Send Messages ✓
# - Embed Links ✓
# - Read Message History ✓

# Check bot is actually in the channel
# (In Discord, verify @NexusCommander is in the channel)
```

### **"Workflow not progressing"**

```bash
# Check full logs
./scripts/deploy-docker.sh logs nexusops | tail -50

# Look for ERROR or exception messages
# Common issues:
# - MCP connection error (not critical, continues anyway)
# - Discord session closed (bot stopped)
# - Database connection lost (check PostgreSQL)
```

---

## Quick Status Matrix

| Component | Command | Expected |
|-----------|---------|----------|
| **Docker** | `docker-compose ps` | All "Up" |
| **Kubernetes** | `kubectl get pods -n nexusops` | All "Running" |
| **PostgreSQL** | `docker-compose exec postgres pg_isready` | "accepting connections" |
| **Redis** | `docker-compose exec redis redis-cli ping` | "PONG" |
| **NexusOps** | `./scripts/deploy-docker.sh logs` | "Discord bot ready" |
| **Discord** | Channel messages | 4+ messages from bot |
| **Database** | `SELECT COUNT(*) FROM nexusops.incidents` | 1+ |

---

## Verification Checklist

Run through this checklist:

- [ ] Services are running (`docker-compose ps` or `kubectl get pods`)
- [ ] PostgreSQL is accepting connections
- [ ] Redis is responding (Docker Compose only)
- [ ] Logs show "Discord bot ready"
- [ ] No ERROR messages in logs
- [ ] Discord channel is visible in your server
- [ ] Bot is in the Discord channel
- [ ] (Optional) Run `python test_demo_simple.py`
- [ ] Messages appear in Discord
- [ ] Incident created in database

**All checked?** ✅ **NexusOps is working!**

---

## Support

If something doesn't work:

1. **Check logs first**: `./scripts/deploy-docker.sh logs`
2. **Run diagnostics**: `./scripts/deploy-docker.sh test`
3. **Review environment**: `cat .env | grep -v "^#"`
4. **See troubleshooting**: `docs/PRODUCTION_DEPLOYMENT.md#troubleshooting`

---

**Last Updated**: April 24, 2026
**Version**: 1.0.0
