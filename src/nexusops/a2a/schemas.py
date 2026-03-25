from __future__ import annotations

import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field


class ProposedAction(BaseModel):
    tool: str
    params: list[str] = Field(default_factory=list)
    terraform_plan_summary: str = ""


class TaskCard(BaseModel):
    """A2A-inspired task payload from Remediator to Auditor."""

    task_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    correlation_id: str = ""
    risk_level: Literal["low", "medium", "high"] = "medium"
    proposed_actions: list[ProposedAction] = Field(default_factory=list)
    evidence: dict[str, Any] = Field(default_factory=dict)
    audit_seq: int | None = None
    prev_audit_hash: str | None = None

    def to_json_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


class AuditDecision(BaseModel):
    decision: Literal["approved", "rejected"]
    reasons: list[str] = Field(default_factory=list)
    controls_checked: list[str] = Field(default_factory=list)
