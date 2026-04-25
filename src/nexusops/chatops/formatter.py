"""
Format agent outputs and state into chat-friendly markdown messages.

Adapts JSON/dict agent results to platform-agnostic message format.
"""

from typing import Any


class MessageFormatter:
    """Convert NexusOps state → chat messages."""

    @staticmethod
    def format_alert(incident_id: str, alert_data: dict) -> str:
        """Format incident detection alert."""
        severity = alert_data.get("severity", "UNKNOWN").upper()
        summary = alert_data.get("summary", "Incident detected")

        emoji = {
            "CRITICAL": "🔴",
            "HIGH": "🟠",
            "MEDIUM": "🟡",
            "LOW": "🟢",
        }.get(severity, "⚠️")

        return f"""{emoji} **ALERT: {incident_id}**
{summary}
Severity: {severity}
Investigating..."""

    @staticmethod
    def format_investigation_results(
        incident_id: str,
        evidence: dict,
    ) -> str:
        """Format investigation findings."""
        lines = [f"📋 **Investigation Results** ({incident_id})"]

        # Format evidence by category
        if "infrastructure_context" in evidence:
            lines.append("**Infrastructure Context:**")
            for context in evidence["infrastructure_context"]:
                lines.append(f"  • {context}")

        if "recent_changes" in evidence:
            lines.append("**Recent Changes:**")
            for change in evidence["recent_changes"]:
                lines.append(f"  • {change}")

        if "error_indicators" in evidence:
            lines.append("**Error Indicators:**")
            for error in evidence["error_indicators"]:
                lines.append(f"  • {error}")

        if "root_cause_hypothesis" in evidence:
            lines.append(f"**Root Cause Hypothesis:**")
            lines.append(f"  {evidence['root_cause_hypothesis']}")

        return "\n".join(lines)

    @staticmethod
    def format_remediation_proposal(
        incident_id: str,
        proposal: dict,
    ) -> str:
        """Format remediation proposal for approval."""
        lines = [f"💡 **Remediation Proposal** ({incident_id})"]
        lines.append("")

        description = proposal.get("description", "")
        if description:
            lines.append(f"{description}")
            lines.append("")

        # Actions
        actions = proposal.get("actions", [])
        if actions:
            lines.append("**Proposed Actions:**")
            for i, action in enumerate(actions, 1):
                lines.append(f"  {i}. {action}")
            lines.append("")

        # Risk assessment
        risk_level = proposal.get("risk_level", "UNKNOWN").upper()
        risk_emoji = {
            "CRITICAL": "🔴",
            "HIGH": "🟠",
            "MEDIUM": "🟡",
            "LOW": "🟢",
        }.get(risk_level, "❓")

        lines.append(f"**Risk Level:** {risk_emoji} {risk_level}")

        # Estimated impact
        if "estimated_impact" in proposal:
            lines.append(f"**Estimated Impact:** {proposal['estimated_impact']}")

        # Approval prompt
        lines.append("")
        lines.append(
            "**Proceed?** React with ✅ to approve, ❌ to reject, or type `/approve` / `/reject`"
        )

        return "\n".join(lines)

    @staticmethod
    def format_approval_recorded(
        incident_id: str,
        approver_name: str,
        approval_type: str,
        timestamp: str,
    ) -> str:
        """Format approval confirmation."""
        return f"""✅ **Approval Recorded** ({incident_id})
Approver: {approver_name}
Type: {approval_type}
Time: {timestamp}
Executing remediation..."""

    @staticmethod
    def format_execution_started(
        incident_id: str,
        actions: list[str],
    ) -> str:
        """Format execution notification."""
        lines = [f"⚙️ **Executing Remediation** ({incident_id})"]
        lines.append("")

        for action in actions:
            lines.append(f"  $ {action}")

        lines.append("")
        lines.append("Monitoring outcome...")

        return "\n".join(lines)

    @staticmethod
    def format_execution_result(
        incident_id: str,
        success: bool,
        result: dict,
    ) -> str:
        """Format execution outcome."""
        emoji = "✅" if success else "❌"
        status = "SUCCESS" if success else "FAILED"

        lines = [f"{emoji} **Execution {status}** ({incident_id})"]
        lines.append("")

        # Outcome summary
        if "summary" in result:
            lines.append(f"**Summary:** {result['summary']}")

        # Command outputs
        if "outputs" in result:
            lines.append("**Output:**")
            for output in result["outputs"]:
                # Truncate long outputs
                if len(output) > 200:
                    output = output[:200] + "..."
                lines.append(f"  ```\n{output}\n  ```")

        # Errors
        if "errors" in result and result["errors"]:
            lines.append("**Errors:**")
            for error in result["errors"]:
                lines.append(f"  ⚠️ {error}")

        return "\n".join(lines)

    @staticmethod
    def format_incident_resolved(
        incident_id: str,
        duration_seconds: float,
        metrics: dict,
    ) -> str:
        """Format incident resolution summary."""
        duration_min = int(duration_seconds / 60)
        duration_sec = int(duration_seconds % 60)

        lines = [f"🎉 **Incident Resolved** ({incident_id})"]
        lines.append("")

        lines.append(f"**Duration:** {duration_min}m {duration_sec}s")

        # Summary metrics
        if "approvals_count" in metrics:
            lines.append(f"**Approvals:** {metrics['approvals_count']}")

        if "executions_count" in metrics:
            lines.append(f"**Executions:** {metrics['executions_count']}")

        if "audit_records_count" in metrics:
            lines.append(f"**Audit Records:** {metrics['audit_records_count']}")

        # Final status
        if "final_status" in metrics:
            lines.append(f"**Final Status:** {metrics['final_status']}")

        lines.append("")
        lines.append("✅ All systems nominal. Incident closed.")

        return "\n".join(lines)

    @staticmethod
    def format_rejection(
        incident_id: str,
        rejector_name: str,
        reason: str = "",
    ) -> str:
        """Format proposal rejection."""
        lines = [f"❌ **Proposal Rejected** ({incident_id})"]
        lines.append(f"Rejected by: {rejector_name}")

        if reason:
            lines.append(f"Reason: {reason}")

        lines.append("")
        lines.append("Incident workflow halted.")

        return "\n".join(lines)

    @staticmethod
    def format_approval_timeout(incident_id: str) -> str:
        """Format approval timeout."""
        return f"""⏱️ **Approval Timeout** ({incident_id})
No approval received within 5 minutes.
Incident workflow halted.

To resume, comment with `/approve` or escalate to on-call."""

    @staticmethod
    def format_context_summary(
        incident_id: str,
        messages: list[dict],
        status: str,
    ) -> str:
        """Format thread summary (TL;DR) for new channel members."""
        lines = ["📌 **Thread Summary (TL;DR)**"]
        lines.append("")
        lines.append(f"**Incident:** {incident_id}")
        lines.append(f"**Status:** {status}")
        lines.append("")

        lines.append("**Timeline:**")
        for msg in messages[-10:]:  # Last 10 messages
            timestamp = msg.get("timestamp", "?")
            author = msg.get("author", "Unknown")
            preview = msg.get("content", "")[:80]
            lines.append(f"  • {timestamp}: {author}: {preview}")

        lines.append("")
        lines.append("[Full thread above] [Audit log: `/audit-log`]")

        return "\n".join(lines)

    @staticmethod
    def format_status_query_result(
        cluster_status: dict,
    ) -> str:
        """Format cluster health status query response."""
        lines = ["🔍 **Cluster Status**"]
        lines.append("")

        # Nodes
        if "nodes" in cluster_status:
            nodes = cluster_status["nodes"]
            lines.append(
                f"**Nodes:** {nodes.get('ready', 0)}/{nodes.get('total', 0)} Ready"
            )

        # Pods
        if "pods" in cluster_status:
            pods = cluster_status["pods"]
            lines.append(f"**Pods:** {pods.get('running', 0)} Running")
            if pods.get("failed", 0) > 0:
                lines.append(f"  ⚠️ {pods['failed']} Failed")

        # Services
        if "services" in cluster_status:
            lines.append(f"**Services:** {cluster_status['services']} healthy")

        # Last incident
        if "last_incident" in cluster_status:
            lines.append(f"**Last Incident:** {cluster_status['last_incident']}")

        return "\n".join(lines)
