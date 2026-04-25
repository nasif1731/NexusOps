import asyncio
import os
from dotenv import load_dotenv
from src.nexusops.chatops.orchestrator import NexusCommander
from src.nexusops.chatops.db.config import get_db_manager

async def demo_pod_crash():
    # Load environment
    load_dotenv()
    
    # Initialize database (must happen before creating orchestrator)
    db_manager = get_db_manager()
    db_manager.init_db()
    print("✅ Database initialized")
    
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
    
    # Verify in database
    print("\n📊 Verifying incident in database...")
    from src.nexusops.chatops.db.config import get_session
    from src.nexusops.chatops.db.models import Incident
    
    session = get_session()
    latest = session.query(Incident).order_by(Incident.created_at.desc()).first()
    if latest:
        print(f"   ✅ Incident recorded: {latest.incident_id}")
        print(f"   Status: {latest.status}")
        print(f"   Channel: {latest.channel_id}")
        print(f"   Created: {latest.created_at}")
    else:
        print("   ⚠️  No incidents found in database yet")
    session.close()
    
    print("\n✅ Demo complete!")
    await commander.stop()

if __name__ == "__main__":
    asyncio.run(demo_pod_crash())
