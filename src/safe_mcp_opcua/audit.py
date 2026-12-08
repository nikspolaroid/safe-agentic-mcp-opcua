"""Tamper-evident audit log (safety layer 6).

Every tool call, policy decision, approval and execution is appended as one JSON line.
Each line stores the SHA-256 of the previous line, so editing or deleting a past entry
breaks the chain and `verify()` reports where.
"""

from __future__ import annotations

import hashlib
import json
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

GENESIS = "0" * 64


def _digest(prev: str, body: dict[str, Any]) -> str:
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256((prev + canonical).encode("utf-8")).hexdigest()


class AuditLog:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def _last_hash(self) -> str:
        if not self.path.exists():
            return GENESIS
        last = GENESIS
        with self.path.open(encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    last = json.loads(line)["hash"]
        return last

    def append(self, event: str, **fields: Any) -> dict[str, Any]:
        with self._lock:
            prev = self._last_hash()
            body = {
                "time": datetime.now(UTC).isoformat(timespec="milliseconds"),
                "event": event,
                **fields,
                "prev": prev,
            }
            entry = {**body, "hash": _digest(prev, body)}
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
            return entry


def verify(path: str | Path) -> tuple[bool, int | None]:
    """Return (True, None) if the chain is intact, else (False, first bad line number)."""
    prev = GENESIS
    path = Path(path)
    if not path.exists():
        return True, None
    with path.open(encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, start=1):
            if not line.strip():
                continue
            entry = json.loads(line)
            stored = entry.pop("hash")
            if entry.get("prev") != prev or _digest(prev, entry) != stored:
                return False, lineno
            prev = stored
    return True, None
