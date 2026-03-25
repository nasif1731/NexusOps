from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def _read_last_hash(path: Path) -> str | None:
    if not path.is_file():
        return None
    last = None
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                last = json.loads(line).get("hash")
            except json.JSONDecodeError:
                continue
    return last


def append_audit_record(path: Path, entry: dict[str, Any]) -> dict[str, Any]:
    """Append one JSONL line with SHA-256 chain: hash(h_prev + canonical(entry))."""
    path.parent.mkdir(parents=True, exist_ok=True)
    prev = _read_last_hash(path)
    canonical = json.dumps(entry, sort_keys=True, default=str)
    preimage = (prev or "") + canonical
    digest = hashlib.sha256(preimage.encode("utf-8")).hexdigest()
    record = {"hash": digest, "prev_hash": prev, "entry": entry}
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, default=str) + "\n")
    return record
