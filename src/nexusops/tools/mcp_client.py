from __future__ import annotations

import asyncio
import json
import os
import subprocess
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def load_mcp_servers(config_path: Path) -> dict[str, Any]:
    if not config_path.is_file():
        return {}
    return json.loads(config_path.read_text(encoding="utf-8")).get("servers", {})


async def _call_first_matching_tool(
    session: ClientSession,
    name_substrings: list[str],
    arguments: dict[str, Any],
) -> tuple[str | None, Any]:
    tools = await session.list_tools()
    chosen: str | None = None
    for t in tools.tools:
        low = t.name.lower()
        for sub in name_substrings:
            if sub.lower() in low:
                chosen = t.name
                break
        if chosen:
            break
    if not chosen and tools.tools:
        chosen = tools.tools[0].name
    if not chosen:
        return None, None
    result = await session.call_tool(chosen, arguments)
    chunks: list[str] = []
    if result.content:
        for c in result.content:
            if hasattr(c, "text"):
                chunks.append(getattr(c, "text", "") or "")
    return chosen, "\n".join(chunks) or str(result)


async def _with_server(
    config_path: Path,
    server_name: str,
    coro_factory,
) -> Any:
    servers = load_mcp_servers(config_path)
    spec = servers.get(server_name)
    if not spec:
        return {"error": f"no MCP server '{server_name}' in config"}
    env = {**os.environ, **spec.get("env", {})}
    params = StdioServerParameters(
        command=spec["command"],
        args=list(spec.get("args", [])),
        env=env,
    )
    try:
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                return await coro_factory(session)
    except Exception as e:  # noqa: BLE001 - demo resilience
        return {"error": str(e)}


async def gather_mcp_evidence(config_path: Path) -> dict[str, Any]:
    """Best-effort Terraform registry + Docker signals via MCP; CLI fallbacks."""

    out: dict[str, Any] = {"terraform": {}, "docker": {}}

    async def tf_session(s: ClientSession) -> dict[str, Any]:
        name, body = await _call_first_matching_tool(
            s,
            ["provider", "search", "module", "registry", "schema"],
            {"query": "kubernetes"},
        )
        return {"tool": name, "body": (body or "")[:8000]}

    async def dk_session(s: ClientSession) -> dict[str, Any]:
        name, body = await _call_first_matching_tool(
            s,
            ["list", "ps", "container", "docker"],
            {},
        )
        return {"tool": name, "body": (body or "")[:8000]}

    out["terraform"] = await _with_server(config_path, "terraform", tf_session)
    out["docker"] = await _with_server(config_path, "docker", dk_session)

    # Host fallback when MCP docker did not return useful text
    if not str(out.get("docker", {}).get("body", "")).strip() or out["docker"].get("error"):
        out["docker"]["fallback_cli"] = _docker_ps_fallback()

    return out


def _docker_ps_fallback() -> str:
    try:
        r = subprocess.run(
            ["docker", "ps", "--format", "{{.Names}}\t{{.Status}}"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if r.returncode == 0:
            return r.stdout[:8000]
        return f"docker ps failed: {r.stderr}"
    except Exception as e:  # noqa: BLE001
        return f"docker ps unavailable: {e}"


def gather_mcp_evidence_sync(config_path: Path) -> dict[str, Any]:
    return asyncio.run(gather_mcp_evidence(config_path))
