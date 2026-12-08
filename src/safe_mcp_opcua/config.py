"""Runtime settings, read from environment variables with safe defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    opcua_url: str
    policy_path: Path
    state_dir: Path
    username: str | None
    password: str | None
    dry_run: bool

    @property
    def audit_path(self) -> Path:
        return self.state_dir / "audit.jsonl"

    @property
    def proposals_path(self) -> Path:
        return self.state_dir / "proposals.json"

    @property
    def killswitch_path(self) -> Path:
        return self.state_dir / "KILL"


def load() -> Settings:
    root = Path(__file__).resolve().parents[2]
    return Settings(
        opcua_url=os.getenv("OPCUA_URL", "opc.tcp://localhost:4840/safe-cell/"),
        policy_path=Path(os.getenv("POLICY_PATH", root / "policies" / "default.yaml")),
        state_dir=Path(os.getenv("STATE_DIR", root / "state")),
        username=os.getenv("OPCUA_USER"),
        password=os.getenv("OPCUA_PASSWORD"),
        dry_run=os.getenv("DRY_RUN", "false").lower() in ("1", "true", "yes"),
    )
