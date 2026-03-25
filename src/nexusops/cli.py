from __future__ import annotations

import asyncio
import json
import uuid
from typing import Any

import typer

from nexusops import __version__
from nexusops.audit_log import append_audit_record
from nexusops.config import audit_log_path, mock_llm
from nexusops.graph.build import build_graph

app = typer.Typer(no_args_is_help=True, add_completion=False)


@app.callback()
def _main() -> None:
    pass


@app.command("version")
def cmd_version() -> None:
    typer.echo(__version__)


@app.command("run-demo")
def cmd_run_demo(
    thread_id: str = typer.Option("demo-thread", help="LangGraph checkpointer thread id"),
) -> None:
    """Run synthetic incident → MCP investigate → Crew propose → Auditor → kubectl execute."""

    async def _run() -> dict[str, Any]:
        graph = build_graph()
        telemetry = {
            "type": "demo",
            "severity": "high",
            "summary": "Nginx deployment scaled to zero / unhealthy",
        }
        initial: dict[str, Any] = {
            "telemetry_event": telemetry,
            "incident_id": str(uuid.uuid4()),
            "infrastructure_logs": [],
            "audit_trail": [],
        }
        config = {"configurable": {"thread_id": thread_id}}
        append_audit_record(
            audit_log_path(),
            {"step": "demo_start", "incident_id": initial["incident_id"], "telemetry": telemetry},
        )
        return await graph.ainvoke(initial, config)

    if mock_llm():
        typer.echo("NEXUSOPS_MOCK_LLM=true — using deterministic Crew/audit stubs.")
    out = asyncio.run(_run())
    typer.echo(json.dumps(out, indent=2, default=str))


@app.command("print-graph")
def cmd_print_graph() -> None:
    """Print Mermaid outline of the LangGraph (requires graphviz optional deps may apply)."""
    g = build_graph()
    try:
        typer.echo(g.get_graph().draw_mermaid())
    except Exception as e:  # noqa: BLE001
        typer.echo(f"(mermaid unavailable: {e})")
        typer.echo(
            "Linear flow: supervisor -> monitor|reject -> investigate -> remediate_plan -> "
            "audit -> execute|reject -> END"
        )


def main() -> None:
    app()


if __name__ == "__main__":
    main()
