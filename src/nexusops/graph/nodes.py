from __future__ import annotations

import uuid
from typing import Any, Literal

from nexusops.a2a.client import submit_task_card_http
from nexusops.a2a.schemas import TaskCard
from nexusops.audit_log import append_audit_record
from nexusops.config import (
    audit_log_path,
    auditor_url,
    mock_llm,
    mcp_config_path,
    openai_model,
)
from nexusops.graph.state import NexusState
from nexusops.tools.kubectl import deployment_ready_summary, run_kubectl
from nexusops.tools.mcp_client import gather_mcp_evidence


def _trail(step: str, **extra: Any) -> list[dict[str, Any]]:
    return [{"step": step, **extra}]


def supervisor_node(state: NexusState) -> dict[str, Any]:
    ev = state.get("telemetry_event") or {}
    incident_id = state.get("incident_id") or str(uuid.uuid4())
    correlation_id = state.get("correlation_id") or incident_id
    status = "investigating"
    route = "continue"
    if ev.get("type") in ("deployment_unhealthy", "synthetic_outage", "demo"):
        status = "open"
        route = "continue"
    elif ev.get("type") == "noop":
        status = "closed"
        route = "stop"
    logs = list(state.get("infrastructure_logs") or [])
    logs.append(f"Supervisor: event={ev.get('type')} sev={ev.get('severity')} route={route}")
    return {
        "incident_id": incident_id,
        "correlation_id": correlation_id,
        "incident_status": status,
        "infrastructure_logs": logs,
        "current_crew": "supervisor",
        "next_route": route,
        "k8s_namespace": state.get("k8s_namespace") or ev.get("namespace") or "default",
        "k8s_deployment": state.get("k8s_deployment") or ev.get("deployment") or "nexusops-nginx",
        "audit_trail": _trail("supervisor", incident_status=status, next_route=route),
    }


def monitor_node(state: NexusState) -> dict[str, Any]:
    logs = list(state.get("infrastructure_logs") or [])
    ev = state.get("telemetry_event") or {}
    if ev.get("type") in ("deployment_unhealthy", "synthetic_outage", "demo"):
        logs.append("MonitorAgent: ALERT deployment unhealthy / zero replicas detected")
    else:
        logs.append("MonitorAgent: steady state")
    return {
        "infrastructure_logs": logs,
        "current_crew": "monitor",
        "audit_trail": _trail("monitor"),
    }


async def investigate_node(state: NexusState) -> dict[str, Any]:
    logs = list(state.get("infrastructure_logs") or [])
    
    # Try to gather MCP evidence, but don't fail if unavailable
    evidence = {}
    try:
        evidence = await gather_mcp_evidence(mcp_config_path())
        logs.append("Investigate: MCP evidence gathered (terraform + docker)")
    except Exception as e:
        logs.append(f"Investigate: MCP evidence skipped ({str(e)[:50]})")
    
    return {
        "mcp_evidence": evidence,
        "infrastructure_logs": logs,
        "current_crew": "investigate",
        "audit_trail": _trail("investigate", mcp_keys=list(evidence.keys())),
    }


def remediate_plan_node(state: NexusState) -> dict[str, Any]:
    from nexusops.crew.runner import remediate_with_crew
    card = remediate_with_crew(state, mock_llm=mock_llm(), model=openai_model())
    logs = list(state.get("infrastructure_logs") or [])
    logs.append(f"Remediator: proposed {len(card.proposed_actions)} action(s)")
    return {
        "task_card": card.to_json_dict(),
        "proposed_actions": [a.model_dump() for a in card.proposed_actions],
        "infrastructure_logs": logs,
        "current_crew": "remediator",
        "audit_trail": _trail("remediator", task_id=card.task_id),
    }


def audit_node(state: NexusState) -> dict[str, Any]:
    from nexusops.crew.runner import auditor_decision_from_crew
    raw = state.get("task_card") or {}
    card = TaskCard.model_validate(raw)
    url = auditor_url()
    if url:
        decision = submit_task_card_http(url, card)
    else:
        decision = auditor_decision_from_crew(card, mock_llm=mock_llm(), model=openai_model())
    logs = list(state.get("infrastructure_logs") or [])
    logs.append(f"Auditor: {decision.decision}")
    proposed_action: dict[str, Any] | None = None
    if decision.decision == "approved" and card.proposed_actions:
        proposed_action = card.proposed_actions[0].model_dump()
    return {
        "audit_decision": decision.decision,
        "audit_reasons": decision.reasons,
        "controls_checked": decision.controls_checked,
        "proposed_action": proposed_action or {},
        "infrastructure_logs": logs,
        "current_crew": "auditor",
        "audit_trail": _trail(
            "auditor",
            decision=decision.decision,
            controls_checked=decision.controls_checked,
        ),
    }


def execute_remediation_node(state: NexusState) -> dict[str, Any]:
    action = state.get("proposed_action") or {}
    logs = list(state.get("infrastructure_logs") or [])
    ns = state.get("k8s_namespace") or "default"
    dep = state.get("k8s_deployment") or "nexusops-nginx"
    if not action:
        logs.append("Execute: skipped — no proposed action")
        append_audit_record(
            audit_log_path(),
            {"step": "execute", "status": "skipped", "incident_id": state.get("incident_id")},
        )
        return {
            "incident_status": "failed_execution",
            "infrastructure_logs": logs,
            "audit_trail": _trail("execute_skipped"),
        }
    if action.get("tool") == "kubectl":
        params = list(action.get("params") or [])
        r = run_kubectl(params)
        ok = r.returncode == 0
        logs.append(f"Execute kubectl: rc={r.returncode} stdout={r.stdout[:500]}")
        append_audit_record(
            audit_log_path(),
            {
                "step": "kubectl",
                "incident_id": state.get("incident_id"),
                "params": params,
                "returncode": r.returncode,
                "stderr_tail": (r.stderr or "")[-2000:],
            },
        )
        summary = deployment_ready_summary(ns, dep)
        logs.append(f"Post-check: {summary}")
        if ok:
            append_audit_record(
                audit_log_path(),
                {
                    "step": "execute_ok",
                    "incident_id": state.get("incident_id"),
                    "params": params,
                    "post_check": summary,
                },
            )
        return {
            "incident_status": "remediated" if ok else "remediation_error",
            "infrastructure_logs": logs,
            "messages": [summary],
            "audit_trail": _trail("execute", tool="kubectl", returncode=r.returncode),
        }
    logs.append(f"Execute: unsupported tool {action.get('tool')}")
    return {
        "incident_status": "unsupported_tool",
        "infrastructure_logs": logs,
        "audit_trail": _trail("execute_unsupported", tool=action.get("tool")),
    }


def reject_node(state: NexusState) -> dict[str, Any]:
    logs = list(state.get("infrastructure_logs") or [])
    logs.append("Flow stopped: audit rejected or noop")
    append_audit_record(
        audit_log_path(),
        {
            "step": "rejected",
            "incident_id": state.get("incident_id"),
            "audit_reasons": state.get("audit_reasons"),
        },
    )
    return {
        "incident_status": "rejected" if state.get("audit_decision") == "rejected" else "closed",
        "infrastructure_logs": logs,
        "audit_trail": _trail("reject", audit_decision=state.get("audit_decision")),
    }


def route_after_supervisor(state: NexusState) -> Literal["monitor", "end"]:
    return "end" if state.get("next_route") == "stop" else "monitor"


def route_after_audit(state: NexusState) -> Literal["execute", "reject"]:
    return "execute" if state.get("audit_decision") == "approved" else "reject"
