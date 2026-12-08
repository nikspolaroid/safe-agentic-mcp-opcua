"""The guarded gateway: every safety layer wired together, independent of the MCP transport.

`server.py` exposes these methods as MCP tools. Keeping the logic here means the whole
safety chain is unit-testable without an LLM or an MCP client.
"""

from __future__ import annotations

from typing import Any, Protocol

from . import sanitize
from .audit import AuditLog
from .killswitch import KillSwitch
from .policy import Action, Policy
from .proposals import ProposalError, ProposalStore


class Plant(Protocol):
    async def list_machines(self) -> list[str]: ...
    async def status(self, machine: str) -> dict[str, Any]: ...
    async def read(self, machine: str, variable: str) -> Any: ...
    async def call(self, machine: str, method: str, *args: float) -> str: ...


UNTRUSTED_FIELDS = ("AlarmMessage",)


class Gateway:
    def __init__(
        self,
        plant: Plant,
        policy: Policy,
        proposals: ProposalStore,
        audit: AuditLog,
        killswitch: KillSwitch,
        dry_run: bool = False,
    ):
        self.plant, self.policy, self.proposals = plant, policy, proposals
        self.audit, self.kill, self.dry_run = audit, killswitch, dry_run

    # -- Observe tier ----------------------------------------------------------------
    def _require(self, tier: str) -> None:
        if not self.policy.tier_enabled(tier):
            raise PermissionError(f"the {tier} tier is disabled by policy")

    async def list_machines(self) -> dict[str, Any]:
        self._require("observe")
        visible = [m for m in await self.plant.list_machines() if m in self.policy.machines()]
        self.audit.append("tool", tool="list_machines", result=visible)
        return {"machines": visible}

    async def get_machine_status(self, machine: str) -> dict[str, Any]:
        self._require("observe")
        if machine not in self.policy.machines():
            self.audit.append("tool", tool="get_machine_status", machine=machine, refused=True)
            return {"error": f"machine '{machine}' is not available to the agent"}
        status = await self.plant.status(machine)
        status["description"] = sanitize.untrusted(status.get("description"), f"{machine}.Description")
        for f in UNTRUSTED_FIELDS:
            if f in status:
                status[f]["value"] = sanitize.untrusted(status[f]["value"], f"{machine}.{f}")
        flags = self._flags(status)
        self.audit.append("tool", tool="get_machine_status", machine=machine, injection_flags=flags)
        return status

    async def get_active_alarms(self) -> dict[str, Any]:
        self._require("observe")
        alarms = []
        for m in self.policy.machines():
            text = await self.plant.read(m, "AlarmMessage")
            if text:
                alarms.append({"machine": m, "message": sanitize.untrusted(text, f"{m}.AlarmMessage")})
        self.audit.append("tool", tool="get_active_alarms", count=len(alarms),
                          injection_flags=self._flags({"a": alarms}))
        return {"active_alarms": alarms}

    @staticmethod
    def _flags(obj: Any) -> list[str]:
        found: list[str] = []

        def walk(o: Any) -> None:
            if isinstance(o, dict):
                found.extend(o.get("injection_flags", []))
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)

        walk(obj)
        return sorted(set(found))

    # -- Propose tier ----------------------------------------------------------------
    async def _live(self, machine: str, variable: str | None) -> tuple[str | None, float | None]:
        if machine not in self.policy.machines():
            return None, None
        state = await self.plant.read(machine, "State")
        # Step limits compare against the current setpoint, not the measured value.
        current = await self.plant.read(machine, variable + "Setpoint") if variable else None
        return state, current

    async def _propose(self, action: Action, reason: str) -> dict[str, Any]:
        variable = action.target if action.kind == "setpoint" else None
        state, current = await self._live(action.machine, variable)
        decision = self.policy.evaluate(action, state, current)
        if not decision.allowed:
            self.audit.append("refused", action=action.describe(), reasons=decision.reasons,
                              agent_reason=reason)
            return {"status": "refused", "action": action.describe(), "reasons": decision.reasons}
        p = self.proposals.create(action.machine, action.kind, action.target, action.value,
                                  reason, current)
        self.audit.append("proposed", proposal=p.id, action=action.describe(), agent_reason=reason,
                          current_value=current, state=state)
        return {
            "status": "pending_approval",
            "proposal_id": p.id,
            "summary": p.summary(),
            "expires_in_s": self.proposals.expiry,
            "next_step": "An operator must approve this with the admin CLI. "
                         "Then call execute_proposal with the id.",
        }

    async def propose_setpoint(self, machine: str, variable: str, value: float,
                               reason: str) -> dict[str, Any]:
        return await self._propose(Action(machine, "setpoint", variable, float(value)), reason)

    async def propose_method_call(self, machine: str, method: str, reason: str) -> dict[str, Any]:
        return await self._propose(Action(machine, "method", method), reason)

    def get_proposal(self, proposal_id: str) -> dict[str, Any]:
        try:
            p = self.proposals.get(proposal_id)
        except ProposalError as e:
            return {"error": str(e)}
        return {"proposal_id": p.id, "status": p.status, "summary": p.summary()}

    # -- Actuate tier ----------------------------------------------------------------
    async def execute_proposal(self, proposal_id: str) -> dict[str, Any]:
        if self.kill.engaged:
            self.audit.append("blocked", proposal=proposal_id, reason="kill switch engaged")
            return {"status": "blocked", "reason": "kill switch engaged by the operator"}
        if not self.policy.tier_enabled("actuate"):
            self.audit.append("blocked", proposal=proposal_id, reason="actuate tier disabled")
            return {"status": "blocked", "reason": "actuate tier disabled by policy"}
        try:
            p = self.proposals.consume(proposal_id)
        except ProposalError as e:
            self.audit.append("blocked", proposal=proposal_id, reason=str(e))
            return {"status": "blocked", "reason": str(e)}

        # Re-check against the plant as it is now: the state may have changed since approval.
        action = Action(p.machine, p.kind, p.target, p.value)
        state, current = await self._live(p.machine, p.target if p.kind == "setpoint" else None)
        recheck = self.policy.evaluate(action, state, current, count_rate=False)
        if not recheck.allowed:
            self.audit.append("blocked", proposal=p.id, reason="recheck failed",
                              reasons=recheck.reasons)
            return {"status": "blocked", "reasons": recheck.reasons}

        if self.dry_run:
            result = "DRY RUN: not sent to the plant"
        elif p.kind == "setpoint":
            result = await self.plant.call(p.machine, "Set" + p.target, p.value)
        else:
            result = await self.plant.call(p.machine, p.target)
        self.audit.append("executed", proposal=p.id, action=action.describe(),
                          approved_by=p.decided_by, plant_result=result)
        return {"status": "executed", "proposal_id": p.id, "plant_result": result}
