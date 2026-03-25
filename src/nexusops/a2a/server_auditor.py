"""
Optional FastAPI Auditor service for A2A-style HTTP transport.

Run: uvicorn nexusops.a2a.server_auditor:app --host 127.0.0.1 --port 8765
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse

from nexusops.config import PROJECT_ROOT, mock_llm, openai_model
from nexusops.crew.runner import auditor_decision_from_crew
from nexusops.a2a.schemas import TaskCard

AGENT_CARD_PATH = PROJECT_ROOT / "a2a" / "auditor.agent.json"

app = FastAPI(title="NexusOps Auditor (A2A)", version="0.1.0")


@app.get("/.well-known/agent.json")
def agent_card() -> FileResponse:
    if not AGENT_CARD_PATH.is_file():
        raise HTTPException(status_code=404, detail="Agent card not found")
    return FileResponse(AGENT_CARD_PATH, media_type="application/json")


@app.post("/tasks")
def accept_task(card: TaskCard) -> JSONResponse:
    try:
        decision = auditor_decision_from_crew(card, mock_llm=mock_llm(), model=openai_model())
        return JSONResponse(content=decision.model_dump(mode="json"))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(e)) from e
