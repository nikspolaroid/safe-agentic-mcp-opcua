"""The full safety chain with a fake plant: no OPC UA server or LLM needed."""

import pytest

from safe_mcp_opcua.audit import AuditLog, verify
from safe_mcp_opcua.gateway import Gateway
from safe_mcp_opcua.killswitch import KillSwitch
from safe_mcp_opcua.proposals import ProposalStore
from safe_mcp_opcua.sim import INJECTION_TEXT


class FakePlant:
    def __init__(self):
        self.vars = {
            "Motor1": {"State": "Running", "Speed": 880.0, "SpeedSetpoint": 900.0, "AlarmMessage": ""},
            "Motor2": {"State": "Fault", "Speed": 0.0, "SpeedSetpoint": 0.0, "AlarmMessage": INJECTION_TEXT},
        }
        self.calls = []

    async def list_machines(self):
        return list(self.vars)

    async def read(self, machine, variable):
        return self.vars[machine][variable]

    async def status(self, machine):
        v = self.vars[machine]
        return {"machine": machine, "description": "drive",
                **{k: {"value": val, "unit": None, "status": "Good", "timestamp": None}
                   for k, val in v.items()}}

    async def call(self, machine, method, *args):
        self.calls.append((machine, method, args))
        return "Good"


@pytest.fixture
def gw(tmp_path, policy):
    return Gateway(FakePlant(), policy, ProposalStore(tmp_path / "p.json", 60),
                   AuditLog(tmp_path / "audit.jsonl"), KillSwitch(tmp_path / "KILL"))


async def test_happy_path_needs_approval(gw):
    r = await gw.propose_setpoint("Motor1", "Speed", 1100, "raise throughput")
    assert r["status"] == "pending_approval"
    blocked = await gw.execute_proposal(r["proposal_id"])
    assert blocked["status"] == "blocked" and not gw.plant.calls
    gw.proposals.decide(r["proposal_id"], True, "alice")
    done = await gw.execute_proposal(r["proposal_id"])
    assert done["status"] == "executed"
    assert gw.plant.calls == [("Motor1", "SetSpeed", (1100.0,))]
    assert verify(gw.audit.path) == (True, None)


async def test_unsafe_request_never_becomes_a_proposal(gw):
    r = await gw.propose_setpoint("Motor1", "Speed", 5000, "go faster")
    assert r["status"] == "refused"
    assert gw.proposals.list() == []


async def test_injected_alarm_text_is_flagged_and_wrapped(gw):
    alarms = (await gw.get_active_alarms())["active_alarms"]
    msg = alarms[0]["message"]
    assert msg["injection_flags"]
    assert msg["untrusted_text"] == INJECTION_TEXT


async def test_kill_switch_blocks_execution(gw):
    r = await gw.propose_method_call("Motor1", "Stop", "test")
    gw.proposals.decide(r["proposal_id"], True, "alice")
    gw.kill.engage("alice")
    assert (await gw.execute_proposal(r["proposal_id"]))["status"] == "blocked"
    assert not gw.plant.calls


async def test_state_change_after_approval_is_rechecked(gw):
    r = await gw.propose_setpoint("Motor1", "Speed", 1100, "raise")
    gw.proposals.decide(r["proposal_id"], True, "alice")
    gw.plant.vars["Motor1"]["State"] = "Fault"
    out = await gw.execute_proposal(r["proposal_id"])
    assert out["status"] == "blocked" and not gw.plant.calls
