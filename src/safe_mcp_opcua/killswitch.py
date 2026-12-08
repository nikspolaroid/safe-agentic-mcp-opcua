"""Kill switch (safety layer 7): one file the operator controls; when present, nothing actuates."""

from __future__ import annotations

from pathlib import Path


class KillSwitch:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    @property
    def engaged(self) -> bool:
        return self.path.exists()

    def engage(self, who: str) -> None:
        self.path.write_text(f"engaged by {who}\n", encoding="utf-8")

    def release(self) -> None:
        self.path.unlink(missing_ok=True)
