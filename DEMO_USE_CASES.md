# NexusOps Demo Use Cases

## 🎯 Best Use Cases to Demonstrate

### **1. 🔴 Pod Crash & Auto-Remediation** ⭐ BEST FOR DEMO

**Scenario:** Kubernetes pod crashes, NexusOps detects it, proposes restart, and executes.

**What happens:**
1. Pod fails health check
2. Alert sent to Discord
3. Investigation runs (`kubectl get pod`, check logs)
4. Proposes: "Restart the deployment"
5. Team approves in Discord (emoji reaction)
6. NexusOps automatically: `kubectl rollout restart deployment/app`
7. Resolution message confirms pod is back online

**Why it's great:**
- ✅ Visual (people see Discord messages in real-time)
- ✅ Actionable (actually fixes something)
- ✅ Impressive (full workflow visible)
- ✅ Safe (just restarts, no data loss)

---

### **2. 📈 High CPU Usage Alert & Auto-Scale**

**Scenario:** Node reaches 80% CPU, NexusOps auto-scales the deployment.

**What happens:**
1. Monitoring alert: "Pod CPU 85%"
2. Investigation: Queries Prometheus/metrics
3. Proposes: "Scale deployment to 3 replicas"
4. Auto-approved (no approval needed)
5. Executes: `kubectl scale deployment app --replicas=3`
6. Verifies: Load distributed, CPU drops to 40%

**Why it's great:**
- ✅ Shows intelligent remediation
- ✅ Data-driven (shows metrics)
- ✅ Proactive automation

---

### **3. 🔐 Database Connection Failure**

**Scenario:** Database becomes unreachable, workflow detects and alerts.

**What happens:**
1. App tries to connect → timeout
2. Alert: "Database connection failed"
3. Investigation: Checks DB pod status, network policy, credentials
4. Proposes: "Check firewall rules" or "Restart DB pod"
5. Team approves
6. Fix applied, connection restored

**Why it's great:**
- ✅ Common real-world scenario
- ✅ Shows investigation capability
- ✅ Demonstrates workflow stage progression

---

### **4. 🚀 Deployment Failure Detection**

**Scenario:** New deployment has bad image, all pods fail to start.

**What happens:**
1. Deployment stuck in pending state
2. Alert: "Deployment not progressing for 2 minutes"
3. Investigation reveals: "ImagePullBackOff - image not found"
4. Proposes: "Rollback to previous version"
5. Team approves
6. Previous working version deployed, service restored

**Why it's great:**
- ✅ Realistic scenario (happens all the time)
- ✅ Shows root cause analysis
- ✅ Demonstrates rollback capability

---

### **5. 📊 Resource Quota Exceeded**

**Scenario:** PersistentVolumeClaim full, workload can't write.

**What happens:**
1. Alert: "PVC usage 95%"
2. Investigation: Shows what's taking space
3. Proposes: "Expand PVC to 100Gi" or "Clean old logs"
4. Approved
5. Storage expanded or cleaned, issue resolved

**Why it's great:**
- ✅ Shows storage management
- ✅ Proactive prevention

---

### **6. 🔄 Graceful Service Restart**

**Scenario:** Service needs restart for config reload.

**What happens:**
1. Manual trigger: "Service needs restart"
2. Investigation: Shows current version, running since X
3. Proposes: "Rolling restart (0 downtime)"
4. Executes: Kills pods one-by-one, orchestrator respawns
5. Verifies: All pods healthy, no requests dropped

**Why it's great:**
- ✅ Controlled demonstration
- ✅ Shows graceful handling
- ✅ Zero downtime

---

## 🎬 Recommended Demo Flow

### **5-Minute Demo (Choose ONE scenario)**

1. **Start NexusOps** (30 sec)
   ```bash
   ./scripts/deploy-docker.sh up development
   # Wait for "Discord bot ready"
   ```

2. **Trigger Incident** (1 min)
   ```bash
   python test_demo_simple.py
   # Or custom script
   ```

3. **Show in Discord** (2 min)
   - Alert message
   - Investigation results
   - Remediation proposal
   - Approve with emoji
   - Execution and resolution

4. **Show Database** (1 min)
   ```bash
   ./scripts/deploy-docker.sh shell
   SELECT * FROM nexusops.incidents ORDER BY created_at DESC LIMIT 1;
   ```

---

### **15-Minute Deep Dive (TWO scenarios)**

1. **Pod Restart Scenario** (7 min)
   - Simulate pod crash
   - Show full workflow
   - Manual approval
   - Actual restart verification

2. **Resource Scaling Scenario** (7 min)
   - High CPU alert
   - Investigation with metrics
   - Auto-scale execution
   - Load verification

3. **Q&A** (1 min)

---

## 💻 Custom Demo Scripts

### **Script 1: Pod Crash Simulator**

```python
# scripts/demo_pod_crash.py
import asyncio
import subprocess
from src.nexusops.chatops.orchestrator import NexusCommander
from src.nexusops.chatops.db.config import get_engine
from src.nexusops.models import Base

async def demo_pod_crash():
    # Initialize
    engine = get_engine()
    Base.metadata.create_all(engine)
    
    token = os.getenv("DISCORD_TOKEN")
    channel_id = int(os.getenv("DISCORD_CHANNEL_ID"))
    
    commander = NexusCommander(
        discord_token=token,
        channel_id=channel_id,
        db_url="postgresql://nexusops:nexusops@localhost/nexusops"
    )
    
    await commander.start()
    await asyncio.sleep(2)
    
    # Simulate pod crash
    print("📍 Triggering pod crash incident...")
    incident = await commander.trigger_incident({
        "type": "pod_crash",
        "severity": "critical",
        "summary": "nginx-deployment-xyz pod crashed (CrashLoopBackOff)",
        "namespace": "default",
        "pod_name": "nginx-deployment-xyz",
        "error_message": "Application exited with code 1",
        "restart_count": 3,
        "last_log": "Connection refused to database at 10.0.0.5:5432"
    })
    
    print(f"✅ Incident created: {incident}")
    print("⏳ Waiting for workflow to complete...")
    
    await asyncio.sleep(30)  # Let workflow run
    
    print("\n📊 Check Discord for:")
    print("  1. Alert message with incident details")
    print("  2. Investigation results from kubectl")
    print("  3. Remediation proposal (restart pod)")
    print("  4. Approval request (waiting for your reaction)")
    print("\n👉 React with ✅ to approve restart")
    
    await asyncio.sleep(60)  # Wait for approval
    
    await commander.stop()

if __name__ == "__main__":
    asyncio.run(demo_pod_crash())
```

---

### **Script 2: High CPU Scenario**

```python
# scripts/demo_high_cpu.py
import asyncio
from src.nexusops.chatops.orchestrator import NexusCommander

async def demo_high_cpu():
    commander = NexusCommander(...)
    await commander.start()
    
    # Simulate high CPU alert
    incident = await commander.trigger_incident({
        "type": "high_resource_usage",
        "severity": "high",
        "resource_type": "cpu",
        "current_usage": "85%",
        "threshold": "80%",
        "pod_count": 2,
        "container": "app-server",
        "suggestion": "Consider scaling to 3 replicas"
    })
    
    print("📈 Scaling will be auto-proposed by LangGraph...")
    await asyncio.sleep(45)
    await commander.stop()
```

---

### **Script 3: Database Connection Failure**

```python
# scripts/demo_db_failure.py
import asyncio
from src.nexusops.chatops.orchestrator import NexusCommander

async def demo_db_failure():
    commander = NexusCommander(...)
    await commander.start()
    
    incident = await commander.trigger_incident({
        "type": "connectivity_failure",
        "severity": "critical",
        "service": "api-server",
        "target": "postgres-db",
        "error": "Connection refused",
        "duration_seconds": 120,
        "affected_requests": 542,
        "failure_rate": "100%"
    })
    
    print("🔍 Investigation will check DB pod and network policies...")
    await asyncio.sleep(45)
    await commander.stop()
```

---

## 🎯 What to Highlight During Demo

### **For Technical Audience:**
1. **Async/Await Architecture** - Non-blocking I/O with Discord
2. **LangGraph Workflow** - Structured incident response
3. **Database Audit Trail** - Immutable incident records with SHA256 chain
4. **Discord Integration** - Real-time ChatOps
5. **Kubernetes Integration** - MCP tools for automation

### **For Business/Management:**
1. **Faster MTTR** - Mean Time To Resolution
2. **Approval Trails** - Compliance with audit logs
3. **Visibility** - All stakeholders see incident in real-time
4. **Automation** - Reduces manual work
5. **ChatOps** - Team doesn't need special tools, uses Discord

### **For DevOps Team:**
1. **Easy Integration** - Works with existing Discord
2. **Flexible Workflows** - Easy to customize scenarios
3. **Safe Approvals** - Human-in-the-loop for critical actions
4. **Visibility** - Can see what NexusOps is thinking
5. **Extensible** - Easy to add new incident types

---

## ✅ Quick Start: Run Demo Now

### **Easiest Demo (No custom code needed):**

```bash
# Terminal 1: Start services
./scripts/deploy-docker.sh up development

# Wait for "Discord bot ready"

# Terminal 2: Run default test
python test_demo_simple.py

# Watch Discord for messages!
```

---

### **Custom Demo (Choose scenario):**

```bash
# Copy one of the demo scripts above
# Save as: scripts/demo_YOURSCENARIO.py

# Then run:
python scripts/demo_YOURSCENARIO.py

# Watch Discord!
```

---

## 📱 What Viewers Will See in Discord

### **Alert Message**
```
🔴 CRITICAL ALERT
━━━━━━━━━━━━━━━━━━━━
Incident: inc-abc123
Type: Pod Crash
Severity: CRITICAL
Summary: nginx-deployment-xyz crashed

Details:
• Namespace: default
• Pod: nginx-deployment-xyz
• Status: CrashLoopBackOff
• Restarts: 3
• Error: Connection refused to database

⏳ Status: INVESTIGATING
```

### **Investigation Results**
```
📋 INVESTIGATION RESULTS
━━━━━━━━━━━━━━━━━━━━━━
Incident: inc-abc123

Findings:
✗ Pod in CrashLoopBackOff
✗ Application exiting with code 1
✓ Database pod is running
✓ Network connectivity OK
⚠ Database credentials may be incorrect

Root Cause: Application cannot connect to database

Recommended: Restart pod or check DB credentials
```

### **Remediation Proposal**
```
💡 PROPOSED REMEDIATION
━━━━━━━━━━━━━━━━━━━━━━
Incident: inc-abc123

Proposed Action:
🔄 Rolling restart of deployment nginx-deployment

Impact:
• Downtime: 0 seconds (rolling restart)
• Services affected: 1
• Risk level: LOW

Steps:
1. Drain connections (30s)
2. Restart pods one-by-one
3. Verify health checks pass
4. Resume traffic

👇 React to approve/reject
✅ = Approve
❌ = Reject
```

### **Execution & Resolution**
```
⚙️ EXECUTING REMEDIATION
→ Step 1/3: Draining connections...
→ Step 2/3: Restarting pods...
→ Step 3/3: Verifying health...

✅ INCIDENT RESOLVED
━━━━━━━━━━━━━━━━━━━
Resolution Time: 45 seconds
All services back online
Pods: 2/2 Running
```

---

## 🎓 Why These Use Cases Are Effective

| Use Case | Visual | Real-World | Safe | Time |
|----------|--------|-----------|------|------|
| Pod Crash | ⭐⭐⭐ | ⭐⭐⭐ | ✅ | 5 min |
| Auto-Scale | ⭐⭐⭐ | ⭐⭐ | ✅ | 7 min |
| DB Failure | ⭐⭐ | ⭐⭐⭐ | ✅ | 5 min |
| Deployment | ⭐⭐ | ⭐⭐⭐ | ✅ | 5 min |
| Storage | ⭐ | ⭐⭐ | ✅ | 8 min |

**Best Pick: Pod Crash** - Most impressive, realistic, and safe.

---

## 🚀 Ready to Demo?

**Next Steps:**

1. Pick a use case above
2. Run: `./scripts/deploy-docker.sh up development`
3. Run test: `python test_demo_simple.py` OR `python scripts/demo_YOURSCENARIO.py`
4. Watch Discord
5. Approve incident
6. See remediation execute

**Questions to ask during demo:**
- "How long would this take manually?"
- "What if this happened at 3 AM?"
- "How do we keep an audit trail?"
- "Can this work across teams?"

---

**Pick a scenario and let me help you create the custom demo script!** 🎯
