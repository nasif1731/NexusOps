# How to Check if NexusOps is Working

## 🚀 Quickest Way (30 seconds)

### If using Docker Compose:
```bash
./scripts/deploy-docker.sh status
./scripts/deploy-docker.sh test
```

**What you'll see:**
```
✓ PostgreSQL accessible
✓ Redis accessible  
✓ NexusOps accessible at http://localhost:8000
```

### If using Kubernetes:
```bash
kubectl get pods -n nexusops
kubectl get services -n nexusops
```

**What you'll see:**
```
NAME                                    READY   STATUS    RESTARTS
nexusops-orchestrator-xxxxx             1/1     Running   0
postgres-0                              1/1     Running   0

NAME       TYPE        CLUSTER-IP      PORT(S)
nexusops   ClusterIP   10.96.xxx.xxx   80/TCP
postgres   ClusterIP   10.96.xxx.xxx   5432/TCP
```

---

## ✅ Complete Verification (5 minutes)

Run this step by step:

### **Step 1: Check Services Running**

```bash
# Docker Compose
docker-compose ps

# OR Kubernetes
kubectl get pods -n nexusops
```

**Success if you see:**
- ✅ All containers/pods have status "Up" or "Running"
- ✅ No "Exited", "Pending", or "CrashLoopBackOff" states

---

### **Step 2: Check Database Connected**

```bash
# Docker Compose
./scripts/deploy-docker.sh shell
SELECT COUNT(*) FROM nexusops.incidents;
\q

# OR Kubernetes
kubectl exec -it -n nexusops postgres-0 -- psql -U nexusops -d nexusops
SELECT COUNT(*) FROM nexusops.incidents;
\q
```

**Success if:**
- ✅ You can connect without errors
- ✅ Database returns a number (0 or more)

---

### **Step 3: Check Discord Connected**

```bash
# Docker Compose
./scripts/deploy-docker.sh logs nexusops | grep -i "discord"

# OR Kubernetes
kubectl logs -n nexusops -l app=nexusops | grep -i "discord"
```

**Success if you see:**
```
Discord bot ready as NexusCommander#0971
```

---

### **Step 4: Run Test (Creates Real Incident)**

```bash
python test_demo_simple.py
```

**Success if:**
- ✅ Script completes without errors
- ✅ You see "Incident triggered" message
- ✅ You see "Sent message" messages in logs

**Check Discord:**
- ✅ Should see 4+ messages from NexusCommander bot
- ✅ First message: "🔴 ALERT: inc-..."
- ✅ Then: Investigation, Proposal, and Approval messages

---

## 🔍 Automated Verification

Run the verification script:

```bash
# Make executable
chmod +x scripts/verify.sh

# Run verification
./scripts/verify.sh
```

**You'll see:**
```
═══════════════════════════════════════════════════════════
NexusOps Health Check
═══════════════════════════════════════════════════════════

Step 1: Checking Deployment Type...
✓ Docker Compose is running

Step 2: Checking Services...
✓ NexusOps container is running
✓ PostgreSQL container is running
✓ Redis container is running

Step 3: Checking Database...
✓ PostgreSQL is accepting connections
✓ Database tables are initialized (4 tables)
✓ Found 1 incident(s) in database

Step 4: Checking Cache...
✓ Redis is responding

Step 5: Checking Discord Connection...
✓ Discord bot is connected

Step 6: Checking for Errors...
✓ No errors in logs

═══════════════════════════════════════════════════════════
Summary
═══════════════════════════════════════════════════════════

Passed: 11
Failed: 0
Warnings: 0

✓ NexusOps is working!
✓ All systems nominal
```

---

## 🚨 Troubleshooting

### "Services not running"
```bash
# Restart them
./scripts/deploy-docker.sh down
sleep 5
./scripts/deploy-docker.sh up development
```

### "PostgreSQL not responding"
```bash
# Check status
docker-compose logs postgres | tail -20

# Or wait longer
sleep 10
./scripts/deploy-docker.sh test
```

### "Discord bot not connected"
```bash
# Check token
grep DISCORD_TOKEN .env

# Check logs
./scripts/deploy-docker.sh logs nexusops | grep -i "discord\|error" | tail -10
```

### "No messages in Discord"
```bash
# 1. Verify channel ID
grep DISCORD_CHANNEL_ID .env

# 2. Check bot permissions (in Discord settings):
#    - Send Messages ✓
#    - Embed Links ✓
#    - Manage Reactions ✓

# 3. Verify bot is in the channel
#    (In Discord, check who can see the channel)
```

---

## 📊 What Success Looks Like

| Component | Status | Check |
|-----------|--------|-------|
| **Docker Compose** | ✅ Running | `docker-compose ps` → All "Up" |
| **PostgreSQL** | ✅ Connected | `./scripts/deploy-docker.sh shell` → No errors |
| **Discord** | ✅ Connected | Logs show "Discord bot ready" |
| **Database** | ✅ Initialized | `SELECT COUNT(*) FROM nexusops.incidents` → Returns number |
| **Workflow** | ✅ Working | `python test_demo_simple.py` → Messages in Discord |

---

## ⏱️ Time Expectations

| Task | Time | Command |
|------|------|---------|
| Check status | 10 sec | `./scripts/deploy-docker.sh status` |
| Full test | 2 min | `./scripts/deploy-docker.sh test` |
| Demo incident | 30 sec | `python test_demo_simple.py` |
| Full verification | 5 min | `./scripts/verify.sh` |

---

## 🎯 Summary

**If you see all this, it's working:**

```
✓ docker-compose ps shows all containers "Up"
✓ ./scripts/deploy-docker.sh test passes
✓ Logs show "Discord bot ready"
✓ python test_demo_simple.py completes
✓ Messages appear in Discord channel
✓ Database has incidents
```

**Then you're good to go!** 🚀

---

See `docs/VERIFICATION_AND_TESTING.md` for more details.
