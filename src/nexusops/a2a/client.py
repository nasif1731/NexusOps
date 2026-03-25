from __future__ import annotations

from typing import Any

import httpx

from nexusops.a2a.schemas import AuditDecision, TaskCard


def submit_task_card_http(auditor_base_url: str, card: TaskCard, timeout: float = 60.0) -> AuditDecision:
    url = auditor_base_url.rstrip("/") + "/tasks"
    payload = card.to_json_dict()
    with httpx.Client(timeout=timeout) as client:
        r = client.post(url, json=payload)
        r.raise_for_status()
        data = r.json()
    return AuditDecision.model_validate(data)


def submit_task_card_in_process(card: TaskCard, auditor_fn: Any) -> AuditDecision:
    """Invoke local auditor function: (TaskCard) -> AuditDecision."""
    return auditor_fn(card)
