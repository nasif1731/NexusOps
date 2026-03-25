from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict


class NexusState(TypedDict, total=False):
    """Architect state: incident lifecycle, MCP evidence, audit, and routing."""

    incident_id: str
    correlation_id: str
    incident_status: str
    infrastructure_logs: list[str]
    current_crew: str
    proposed_actions: list[dict[str, Any]]
    proposed_action: dict[str, Any]  # primary single action for execution (last approved path)
    task_card: dict[str, Any]
    audit_decision: str | None
    audit_reasons: list[str]
    controls_checked: list[str]
    audit_trail: Annotated[list[dict[str, Any]], operator.add]
    telemetry_event: dict[str, Any]
    mcp_evidence: dict[str, Any]
    next_route: str
    messages: list[str]
    # Demo: k8s target for rollback / scale-up
    k8s_namespace: str
    k8s_deployment: str
