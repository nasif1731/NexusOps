from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parents[2]
VAR_DIR = PROJECT_ROOT / "var"
DEFAULT_MCP_CONFIG = PROJECT_ROOT / "mcp_config.json"


def mcp_config_path() -> Path:
    p = os.getenv("NEXUSOPS_MCP_CONFIG")
    return Path(p) if p else DEFAULT_MCP_CONFIG


def mock_llm() -> bool:
    return os.getenv("NEXUSOPS_MOCK_LLM", "false").lower() in ("1", "true", "yes")


def auditor_url() -> str | None:
    return os.getenv("NEXUSOPS_AUDITOR_URL")


def openai_model() -> str:
    return os.getenv("OPENAI_MODEL", "gpt-4o-mini")


def audit_log_path() -> Path:
    VAR_DIR.mkdir(parents=True, exist_ok=True)
    return VAR_DIR / "audit_log.jsonl"
