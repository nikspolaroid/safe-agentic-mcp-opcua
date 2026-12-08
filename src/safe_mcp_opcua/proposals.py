"""Proposals and human approval (safety layer 4).

The agent can only create proposals. An operator approves or rejects them from a separate
process (the admin CLI), so the model has no tool that can approve its own request.
Approved proposals expire, and each one can be executed exactly once.
"""

from __future__ import annotations

import json
import secrets
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

PENDING, APPROVED, REJECTED, EXECUTED, EXPIRED = (
    "pending",
    "approved",
    "rejected",
    "executed",
    "expired",
)


@dataclass
class Proposal:
    id: str
    machine: str
    kind: str
    target: str
    value: float | None
    reason: str
    current_value: float | None
    created: float
    expires: float
    status: str = PENDING
    decided_by: str | None = None
    decided_at: float | None = None

    def summary(self) -> str:
        if self.kind == "setpoint":
            return f"{self.machine}.{self.target}: {self.current_value} -> {self.value}"
        return f"{self.machine}.{self.target}()"


class ProposalError(Exception):
    pass


class ProposalStore:
    """JSON-file store so the gateway and the operator CLI can share state safely."""

    def __init__(self, path: str | Path, expiry_seconds: int = 60):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.expiry = expiry_seconds

    def _load(self) -> dict[str, dict[str, Any]]:
        if not self.path.exists():
            return {}
        return json.loads(self.path.read_text(encoding="utf-8") or "{}")

    def _save(self, data: dict[str, dict[str, Any]]) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def _expire(self, data: dict[str, dict[str, Any]], now: float) -> None:
        for p in data.values():
            if p["status"] in (PENDING, APPROVED) and now > p["expires"]:
                p["status"] = EXPIRED

    def create(
        self,
        machine: str,
        kind: str,
        target: str,
        value: float | None,
        reason: str,
        current_value: float | None = None,
        now: float | None = None,
    ) -> Proposal:
        now = time.time() if now is None else now
        p = Proposal(
            id="P-" + secrets.token_hex(4),
            machine=machine,
            kind=kind,
            target=target,
            value=value,
            reason=reason,
            current_value=current_value,
            created=now,
            expires=now + self.expiry,
        )
        data = self._load()
        data[p.id] = asdict(p)
        self._save(data)
        return p

    def get(self, pid: str, now: float | None = None) -> Proposal:
        now = time.time() if now is None else now
        data = self._load()
        self._expire(data, now)
        self._save(data)
        if pid not in data:
            raise ProposalError(f"unknown proposal {pid}")
        return Proposal(**data[pid])

    def list(self, status: str | None = None, now: float | None = None) -> list[Proposal]:
        now = time.time() if now is None else now
        data = self._load()
        self._expire(data, now)
        self._save(data)
        items = [Proposal(**p) for p in data.values()]
        return [p for p in items if status is None or p.status == status]

    def decide(self, pid: str, approve: bool, operator: str, now: float | None = None) -> Proposal:
        now = time.time() if now is None else now
        data = self._load()
        self._expire(data, now)
        if pid not in data:
            raise ProposalError(f"unknown proposal {pid}")
        p = data[pid]
        if p["status"] != PENDING:
            raise ProposalError(f"proposal {pid} is {p['status']}, not pending")
        p["status"] = APPROVED if approve else REJECTED
        p["decided_by"] = operator
        p["decided_at"] = now
        self._save(data)
        return Proposal(**p)

    def consume(self, pid: str, now: float | None = None) -> Proposal:
        """Mark an approved proposal as executed. Raises unless it is approved and fresh."""
        now = time.time() if now is None else now
        data = self._load()
        self._expire(data, now)
        if pid not in data:
            self._save(data)
            raise ProposalError(f"unknown proposal {pid}")
        p = data[pid]
        if p["status"] != APPROVED:
            self._save(data)
            raise ProposalError(f"proposal {pid} is {p['status']}; only approved proposals run")
        p["status"] = EXECUTED
        self._save(data)
        return Proposal(**p)
