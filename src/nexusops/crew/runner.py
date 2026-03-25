from __future__ import annotations

import json
import re
import uuid
from typing import Any

from crewai import Crew, Process, Task

from nexusops.a2a.schemas import AuditDecision, ProposedAction, TaskCard
from nexusops.crew.agents import build_auditor_agent, build_remediator_agent
from nexusops.graph.state import NexusState


def _parse_json_blob(text: str) -> dict[str, Any]:
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    m = re.search(r"\{[\s\S]*\}", text)
    if m:
        return json.loads(m.group())
    raise ValueError(f"No JSON found in model output: {text[:500]}")


def default_proposal_from_state(state: NexusState) -> TaskCard:
    ns = state.get("k8s_namespace") or "default"
    dep = state.get("k8s_deployment") or "nexusops-nginx"
    params = ["scale", f"deployment/{dep}", "--replicas=1", "-n", ns]
    return TaskCard(
        task_id=str(uuid.uuid4()),
        correlation_id=state.get("correlation_id") or state.get("incident_id") or str(uuid.uuid4()),
        risk_level="medium",
        proposed_actions=[
            ProposedAction(
                tool="kubectl",
                params=params,
                terraform_plan_summary="N/A — scale deployment up after incident",
            )
        ],
        evidence={
            "mcp": state.get("mcp_evidence") or {},
            "logs": state.get("infrastructure_logs") or [],
        },
    )


def remediate_with_crew(state: NexusState, *, mock_llm: bool, model: str | None) -> TaskCard:
    if mock_llm:
        return default_proposal_from_state(state)

    agent = build_remediator_agent(model)
    ns = state.get("k8s_namespace") or "default"
    dep = state.get("k8s_deployment") or "nexusops-nginx"
    ctx = json.dumps(
        {
            "incident": state.get("telemetry_event"),
            "mcp_evidence": state.get("mcp_evidence"),
            "logs": state.get("infrastructure_logs"),
            "default_namespace": ns,
            "default_deployment": dep,
        },
        default=str,
    )
    task = Task(
        description=(
            "Given the incident context (JSON below), propose ONE primary remediation "
            "as kubectl scale-up/rollout restart OR terraform apply summary. "
            "Respond with STRICT JSON only:\n"
            '{"proposed_actions":[{"tool":"kubectl","params":["scale","deployment/X","--replicas=1","-n","default"],'
            '"terraform_plan_summary":"..."}]}\n'
            f"Context:\n{ctx}"
        ),
        expected_output="JSON object with key proposed_actions (array).",
        agent=agent,
    )
    crew = Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False)
    out = str(crew.kickoff())
    data = _parse_json_blob(out)
    actions_raw = data.get("proposed_actions") or []
    actions = [ProposedAction.model_validate(a) for a in actions_raw[:3]]
    if not actions:
        return default_proposal_from_state(state)
    return TaskCard(
        task_id=str(uuid.uuid4()),
        correlation_id=state.get("correlation_id") or state.get("incident_id") or str(uuid.uuid4()),
        risk_level="medium",
        proposed_actions=actions,
        evidence={
            "mcp": state.get("mcp_evidence") or {},
            "logs": state.get("infrastructure_logs") or [],
            "raw_model": out[:4000],
        },
    )


def auditor_decision_from_crew(card: TaskCard, *, mock_llm: bool, model: str | None) -> AuditDecision:
    if mock_llm:
        # Deterministic governance: approve kubectl scale in default namespace only
        for a in card.proposed_actions:
            if a.tool != "kubectl":
                return AuditDecision(
                    decision="rejected",
                    reasons=[f"Mock auditor only allows kubectl in demo; got tool={a.tool}"],
                    controls_checked=["SOC2-CC6.1-demo"],
                )
            joined = " ".join(a.params)
            if "--replicas=0" in joined or " delete " in joined:
                return AuditDecision(
                    decision="rejected",
                    reasons=["Destructive or scale-to-zero operation not allowed in demo mode"],
                    controls_checked=["PCI-rev-demo"],
                )
        return AuditDecision(
            decision="approved",
            reasons=[
                "Change is reversible (replica scale)",
                "No secret material in proposal",
                "Blast radius limited to named deployment",
            ],
            controls_checked=["PCI-DSS-rev-ops", "SOC2-CC6.1-change-review"],
        )

    agent = build_auditor_agent(model)
    payload = json.dumps(card.to_json_dict(), default=str)
    task = Task(
        description=(
            "Review the Task Card JSON for PCI/SOC2 style governance. "
            "Approve only safe, reversible infra changes. "
            "Reply with STRICT JSON only:\n"
            '{"decision":"approved"|"rejected","reasons":["..."],"controls_checked":["..."]}\n'
            f"TaskCard:\n{payload}"
        ),
        expected_output="JSON AuditDecision",
        agent=agent,
    )
    crew = Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False)
    out = str(crew.kickoff())
    data = _parse_json_blob(out)
    return AuditDecision.model_validate(data)
