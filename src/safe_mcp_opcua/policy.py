"""Policy engine (safety layer 3).

Decides whether an action the agent asks for may become a proposal. The engine is pure:
it takes the policy, the requested action and the current machine state, and returns a
decision with reasons. It never talks to the plant, so it is easy to test exhaustively.
"""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class Action:
    """Something the agent wants to change on a machine."""

    machine: str
    kind: str  # "setpoint" or "method"
    target: str  # variable name for setpoints, method name for method calls
    value: float | None = None

    def describe(self) -> str:
        if self.kind == "setpoint":
            return f"set {self.machine}.{self.target} to {self.value}"
        return f"call {self.machine}.{self.target}()"


@dataclass
class Decision:
    allowed: bool
    reasons: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {"allowed": self.allowed, "reasons": self.reasons}


class Policy:
    def __init__(self, data: dict[str, Any]):
        self.data = data
        self._recent: deque[float] = deque()

    @classmethod
    def load(cls, path: str | Path) -> Policy:
        with open(path, encoding="utf-8") as fh:
            return cls(yaml.safe_load(fh))

    # -- accessors -----------------------------------------------------------------
    def tier_enabled(self, tier: str) -> bool:
        return bool(self.data.get("tiers", {}).get(tier, False))

    @property
    def approval_required(self) -> bool:
        return bool(self.data.get("approval", {}).get("required", True))

    @property
    def approval_expiry(self) -> int:
        return int(self.data.get("approval", {}).get("expiry_seconds", 60))

    def machines(self) -> list[str]:
        return list(self.data.get("machines", {}))

    def variable_rule(self, machine: str, variable: str) -> dict[str, Any] | None:
        return self.data.get("machines", {}).get(machine, {}).get("variables", {}).get(variable)

    def method_rule(self, machine: str, method: str) -> dict[str, Any] | None:
        return self.data.get("machines", {}).get(machine, {}).get("methods", {}).get(method)

    # -- evaluation ----------------------------------------------------------------
    def evaluate(
        self,
        action: Action,
        state: str | None,
        current_value: float | None = None,
        now: float | None = None,
        count_rate: bool = True,
    ) -> Decision:
        """Check an action against every rule. All failing rules are reported, not just the first."""
        reasons: list[str] = []

        if not self.tier_enabled("propose"):
            reasons.append("propose tier is disabled by policy")

        if action.machine not in self.machines():
            reasons.append(f"machine '{action.machine}' is not on the allowlist")
            return Decision(False, reasons)

        if action.kind == "setpoint":
            reasons += self._check_setpoint(action, state, current_value)
        elif action.kind == "method":
            reasons += self._check_method(action, state)
        else:
            reasons.append(f"unknown action kind '{action.kind}'")

        if not reasons and count_rate and not self._rate_ok(now):
            reasons.append("rate limit exceeded: too many actions in the last minute")

        return Decision(not reasons, reasons)

    def _check_setpoint(self, action: Action, state: str | None, current: float | None) -> list[str]:
        rule = self.variable_rule(action.machine, action.target)
        if rule is None:
            return [f"variable '{action.target}' on {action.machine} is not writable by the agent"]
        reasons: list[str] = []
        value = action.value
        if value is None:
            return ["no value given"]
        unit = rule.get("unit", "")
        if value < rule["min"] or value > rule["max"]:
            reasons.append(
                f"{value} {unit} is outside the allowed range {rule['min']} to {rule['max']} {unit}"
            )
        max_step = rule.get("max_step")
        if max_step is not None and current is not None and abs(value - current) > max_step:
            reasons.append(
                f"change of {abs(value - current):g} {unit} exceeds the maximum step of {max_step} {unit}"
            )
        # A setpoint change is done through SetSpeed, so its state precondition applies too.
        set_rule = self.method_rule(action.machine, "Set" + action.target)
        if set_rule and state not in set_rule.get("allowed_states", []):
            reasons.append(
                f"{action.machine} is in state '{state}', setpoint changes need "
                f"{set_rule['allowed_states']}"
            )
        return reasons

    def _check_method(self, action: Action, state: str | None) -> list[str]:
        rule = self.method_rule(action.machine, action.target)
        if rule is None:
            return [f"method '{action.target}' on {action.machine} is not on the allowlist"]
        allowed_states = rule.get("allowed_states")
        if allowed_states and state not in allowed_states:
            return [f"{action.machine} is in state '{state}', {action.target} needs {allowed_states}"]
        return []

    def _rate_ok(self, now: float | None) -> bool:
        limit = self.data.get("rate_limit", {}).get("max_actions_per_minute")
        if not limit:
            return True
        now = time.time() if now is None else now
        while self._recent and now - self._recent[0] > 60:
            self._recent.popleft()
        if len(self._recent) >= limit:
            return False
        self._recent.append(now)
        return True
