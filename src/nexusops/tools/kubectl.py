from __future__ import annotations

import subprocess
from pathlib import Path


def run_kubectl(
    args: list[str],
    *,
    cwd: Path | None = None,
    timeout: float = 120.0,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["kubectl", *args],
        capture_output=True,
        text=True,
        cwd=str(cwd) if cwd else None,
        timeout=timeout,
    )


def deployment_ready_summary(namespace: str, deployment: str) -> str:
    r = run_kubectl(
        [
            "get",
            "deployment",
            deployment,
            "-n",
            namespace,
            "-o",
            "jsonpath={.status.readyReplicas}/{.spec.replicas}",
        ]
    )
    if r.returncode != 0:
        return f"kubectl error: {r.stderr.strip() or r.stdout.strip()}"
    return f"ready_replicas/spec: {r.stdout.strip()}"
