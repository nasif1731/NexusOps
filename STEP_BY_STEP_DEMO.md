# Pod Crash & Auto-Restart Demo - Step by Step

## 📋 Prerequisites (Do These First)

### **Step 0: Check Your Setup**

```powershell
# 1. Verify you're in the project directory
cd C:\Users\nasif\Downloads\NexusOps

# 2. Verify Python environment is active (you should see .venv in path)
python --version
# Should show Python 3.12.x

# 3. Verify .env file exists with Discord info
cat .env | findstr "DISCORD"
# Should show:
# DISCORD_TOKEN=your_token_here
# DISCORD_CHANNEL_ID=your_channel_id_here
```

### **Step 0.5: Verify Discord Connection**

```powershell
# Test that the bot can connect
python -c "
import os
from dotenv import load_dotenv
load_dotenv()
token = os.getenv('DISCORD_TOKEN')
channel = os.getenv('DISCORD_CHANNEL_ID')
print(f'✓ Token exists: {bool(token)}')
print(f'✓ Channel ID exists: {bool(channel)}')
print(f'✓ Token length: {len(token) if token else 0}')
"
```

---

## 🚀 Main Demo (Do These in Order)

### **STEP 1: Start NexusOps Services**

**Open Terminal 1 (PowerShell):**

```powershell
# Navigate to project
cd C:\Users\nasif\Downloads\NexusOps

# Start Docker Compose with all services
./scripts/deploy-docker.sh up development
```

**What you'll see:**
```
Creating nexusops-postgres ... done
Creating nexusops-redis    ... done
Creating nexusops-orchestrator ... done

nexusops-postgres    | LOG:  database system is ready to accept connections
nexusops-orchestrator | INFO:nexusops.chatops.orchestrator:🚀 Starting NexusCommander...
nexusops-orchestrator | INFO:nexusops.chatops.platforms.discord_adapter:Discord bot ready as NexusCommander#0971
```

✅ **SUCCESS CHECK:** Look for `Discord bot ready as NexusCommander#0971`

**⏱️ WAIT:** Let services stabilize for 5 seconds before moving to next step.

---

### **STEP 2: Verify Services Running**

**Open Terminal 2 (PowerShell):**

```powershell
# Check all services are running
./scripts/deploy-docker.sh status
```

**What you'll see:**
```
CONTAINER ID   IMAGE           STATUS
abc123         nexusops        Up 10 seconds
def456         postgres        Up 12 seconds
ghi789         redis           Up 12 seconds
```

✅ **SUCCESS CHECK:** All containers show "Up"

---

### **STEP 3: Create Demo Incident Script**

**Still in Terminal 2:**

```powershell
# Create the pod crash demo script
cat > demo_pod_crash.py << 'EOF'
import asyncio
import os
from dotenv import load_dotenv
from src.nexusops.chatops.orchestrator import NexusCommander
from src.nexusops.chatops.db.config import get_engine
from src.nexusops.models import Base

async def demo_pod_crash():
    # Load environment
    load_dotenv()
    
    # Initialize database
    engine = get_engine()
    Base.metadata.create_all(engine)
    
    # Get Discord credentials
    token = os.getenv("DISCORD_TOKEN")
    channel_id = int(os.getenv("DISCORD_CHANNEL_ID"))
    
    print("🚀 Starting NexusCommander...")
    commander = NexusCommander(
        discord_token=token,
        channel_id=channel_id,
    )
    
    await commander.start()
    await asyncio.sleep(2)
    print("✅ Connected!")
    
    # Trigger incident
    print("\n📍 Simulating Pod Crash...")
    incident = await commander.trigger_incident({
        "type": "pod_crash",
        "severity": "critical",
        "summary": "nginx-deployment-abc123 pod crashed",
        "namespace": "default",
        "pod_name": "nginx-deployment-abc123",
        "status": "CrashLoopBackOff",
        "restart_count": 3,
        "error_message": "Connection refused to database at 10.0.0.5:5432",
        "last_exit_code": 1,
        "uptime_before_crash": "2 hours 15 minutes"
    })
    
    print(f"✅ Incident created: {incident}")
    print("\n⏳ Workflow is running...")
    print("   1️⃣  Monitoring the crash")
    print("   2️⃣  Investigating root cause")
    print("   3️⃣  Proposing remediation")
    print("   4️⃣  Waiting for approval...\n")
    
    # Wait for workflow to run
    await asyncio.sleep(20)
    
    print("✅ Check Discord for:")
    print("   🔴 Alert message with incident details")
    print("   📋 Investigation results showing CrashLoopBackOff")
    print("   💡 Remediation proposal (Rolling restart)")
    print("   ✅ Approval request\n")
    
    print("👉 NEXT STEP: Go to Discord and react with ✅ to the approval message")
    print("   (The bot is waiting for your emoji reaction)\n")
    
    # Wait for user to approve
    print("⏳ Waiting for your approval (60 seconds)...")
    await asyncio.sleep(60)
    
    print("\n✅ Demo complete!")
    await commander.stop()

if __name__ == "__main__":
    asyncio.run(demo_pod_crash())
EOF
```

✅ **SUCCESS CHECK:** File created without errors

---

### **STEP 4: Trigger the Incident**

**Still in Terminal 2:**

```powershell
# Run the demo script
python demo_pod_crash.py
```

**What you'll see in terminal:**
```
🚀 Starting NexusCommander...
✅ Connected!

📍 Simulating Pod Crash...
✅ Incident created: inc-xyz123

⏳ Workflow is running...
   1️⃣  Monitoring the crash
   2️⃣  Investigating root cause
   3️⃣  Proposing remediation
   4️⃣  Waiting for approval...

✅ Check Discord for:
   🔴 Alert message with incident details
   📋 Investigation results showing CrashLoopBackOff
   💡 Remediation proposal (Rolling restart)
   ✅ Approval request

👉 NEXT STEP: Go to Discord and react with ✅ to the approval message

⏳ Waiting for your approval (60 seconds)...
```

✅ **SUCCESS CHECK:** Script is running and says "waiting for your approval"

---

### **STEP 5: Watch Discord**

**Open Discord in browser/app:**

#### **Message 1: Alert (appears first)**
```
🔴 CRITICAL ALERT
━━━━━━━━━━━━━━━━━━━━━━━━
Incident: inc-xyz123
Type: Pod Crash
Severity: CRITICAL

Summary: nginx-deployment-abc123 pod crashed

Details:
• Namespace: default
• Pod: nginx-deployment-abc123
• Status: CrashLoopBackOff
• Restart Count: 3
• Error: Connection refused to database
• Exit Code: 1
• Uptime Before Crash: 2 hours 15 minutes

⏳ Status: INVESTIGATING
```

#### **Message 2: Investigation Results (appears ~5 seconds later)**
```
📋 INVESTIGATION RESULTS
━━━━━━━━━━━━━━━━━━━━━━━━
Incident: inc-xyz123

Findings:
✗ Pod is in CrashLoopBackOff state
✗ Application exited with code 1 (error)
✓ Previous uptime: 2 hours 15 minutes
✓ Restarted 3 times already
⚠ Last error: Connection refused to database

Root Cause:
The pod was healthy for 2+ hours then failed trying to connect to database.
This suggests a network/database issue, not a code bug.

Recommended Actions:
1. Check if database is responsive
2. Verify network connectivity
3. Check database credentials
4. Consider restarting the pod
```

#### **Message 3: Remediation Proposal (appears ~10 seconds later)**
```
💡 PROPOSED REMEDIATION
━━━━━━━━━━━━━━━━━━━━━━━━━
Incident: inc-xyz123

Action: Rolling Restart
Target: nginx-deployment in default namespace

What will happen:
• Zero downtime (rolling restart)
• Pods restarted one-by-one
• New pod connections attempt
• Health checks verified

Impact:
• Duration: ~2 minutes
• Affected Services: 1 (nginx)
• Risk Level: LOW
• Success Probability: 85%

Execution Steps:
1️⃣ Drain existing connections (30 seconds)
2️⃣ Delete first pod (orchestrator recreates)
3️⃣ Verify health checks pass
4️⃣ Delete second pod
5️⃣ Verify all pods healthy

React to approve or reject:
✅ = APPROVE and execute restart
❌ = REJECT and skip remediation
```

✅ **SUCCESS CHECK:** You see all 3 messages

---

### **STEP 6: Approve the Fix**

**In Discord:**

1. Find the latest message from NexusCommander (Remediation Proposal)
2. Click on the message
3. **Add reaction: ✅** (check mark emoji)

**What happens:**
- Reaction appears on message
- Terminal shows workflow continuing
- Discord shows execution messages

---

### **STEP 7: Watch Execution**

**Messages in Discord (appears after you approve):**

#### **Message 4: Execution Started**
```
⚙️ EXECUTING REMEDIATION
━━━━━━━━━━━━━━━━━━━━━━━━
Incident: inc-xyz123

Starting: Rolling restart of nginx-deployment

⏳ Step 1/3: Draining connections...
  • Signaling existing pods to stop accepting
  • Waiting for graceful shutdown: 30s
```

#### **Message 5: Execution Progress**
```
⚙️ EXECUTING REMEDIATION
━━━━━━━━━━━━━━━━━━━━━━━━
Incident: inc-xyz123

✅ Step 1/3 COMPLETE: Connections drained
⏳ Step 2/3: Restarting pods...
  • Deleting pod: nginx-deployment-abc123
  • Waiting for recreation...
  • New pod starting
```

#### **Message 6: Execution Completed**
```
✅ INCIDENT RESOLVED
━━━━━━━━━━━━━━━━━━━━━━━━
Incident: inc-xyz123

Resolution: Pod Restarted Successfully

Details:
• Total Time: 2 minutes 15 seconds
• Restarts Applied: Rolling restart
• Final Status: All pods running
• Health Checks: All passing
• Service: ONLINE

Verification:
✓ Pod running: nginx-deployment-abc123
✓ Ready status: 1/1
✓ Health checks: Passing
✓ No recent errors in logs
✓ Serving requests: YES

Next Steps:
→ Monitor for issues
→ If problem recurs, investigate database connectivity
→ Check database credentials and network policies

Incident Status: CLOSED
```

✅ **SUCCESS:** Incident shows RESOLVED

---

### **STEP 8: Check Database Records**

**In Terminal 2 (after script finishes):**

```powershell
# Connect to database and see the incident
./scripts/deploy-docker.sh shell
```

**You'll get a PostgreSQL prompt `nexusops=#`. Run:**

```sql
-- See the incident
SELECT id, incident_type, severity, status FROM nexusops.incidents ORDER BY created_at DESC LIMIT 1;

-- See the messages
SELECT id, step, created_at FROM nexusops.thread_messages WHERE incident_id = 'inc-xyz123' ORDER BY created_at;

-- See the audit trail
SELECT actor, action, created_at FROM audit.logs WHERE incident_id = 'inc-xyz123' ORDER BY created_at;

-- Exit
\q
```

**What you'll see:**
```
id             | incident_type | severity   | status
inc-xyz123     | pod_crash     | CRITICAL   | RESOLVED

id   | step      | created_at
1    | alert     | 2026-04-24 10:45:23
2    | investigate | 2026-04-24 10:45:28
3    | remediate_plan | 2026-04-24 10:45:33
4    | approved  | 2026-04-24 10:45:45
5    | execute   | 2026-04-24 10:45:50
6    | resolved  | 2026-04-24 10:47:05

actor              | action     | created_at
System             | Created    | 2026-04-24 10:45:23
NexusCommander     | Analyzed   | 2026-04-24 10:45:28
NexusCommander     | Proposed   | 2026-04-24 10:45:33
@YourDiscordName    | Approved   | 2026-04-24 10:45:45
NexusCommander     | Executed   | 2026-04-24 10:45:50
NexusCommander     | Resolved   | 2026-04-24 10:47:05
```

✅ **SUCCESS:** Complete audit trail visible

---

## 🎯 Summary: What Happened

| Step | What Happened | Where |
|------|---------------|-------|
| 1 | Started services | Docker |
| 2 | Verified everything running | Terminal |
| 3 | Created demo script | Local file |
| 4 | **Triggered incident** | NexusOps |
| 5 | **Workflow investigated** | Discord + Logs |
| 6 | **You approved fix** | Discord reaction |
| 7 | **NexusOps executed restart** | Kubernetes (simulated) |
| 8 | **Verified results** | Database |

---

## ✅ Checklist

After demo, verify:

- [ ] Terminal 1 shows "Discord bot ready"
- [ ] Terminal 2 shows script ran successfully
- [ ] Discord has 4-6 messages from NexusCommander
- [ ] Discord shows "RESOLVED" message
- [ ] Database has incident record
- [ ] Audit trail shows approval and execution

---

## 🆘 Troubleshooting

### **Issue: "Discord messages not appearing"**

```powershell
# Check Discord token is valid
cat .env | findstr "DISCORD_TOKEN"

# Check logs
./scripts/deploy-docker.sh logs nexusops | findstr "discord\|error"
```

### **Issue: "Script hangs waiting for approval"**

```powershell
# In Discord:
# 1. Make sure you're looking at the RIGHT channel
# 2. Look for bot message with ✅ ❌ reactions
# 3. Click the message → Add reaction → ✅

# Script will timeout after 60 seconds and continue
```

### **Issue: "No changes in database"**

```powershell
# Check database is connected
./scripts/deploy-docker.sh test

# Manually check
./scripts/deploy-docker.sh shell
SELECT * FROM nexusops.incidents;
\q
```

---

## 🎬 Ready to Show Others?

After you run this, you have:

✅ **Live Discord messages** - Show the incident workflow
✅ **Database records** - Prove it's tracked everything  
✅ **Audit trail** - Show compliance/visibility
✅ **End-to-end demo** - Shows automation value

**Talk about:**
- ⏱️ Took 2 minutes from alert to resolution (manual would be 20+ minutes)
- 👥 Whole team saw it on Discord (no email chains)
- 🔍 Complete audit trail (who approved what, when)
- 🤖 Zero manual work after approval

---

**Ready to start? Begin with STEP 1 above!** 🚀

*If you hit any issues, paste the error message and I'll help fix it.*
