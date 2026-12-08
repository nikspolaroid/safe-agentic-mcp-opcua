"""End to end against the asyncua simulator: real OPC UA, no LLM."""

import asyncio
import socket

from safe_mcp_opcua.audit import AuditLog
from safe_mcp_opcua.gateway import Gateway
from safe_mcp_opcua.killswitch import KillSwitch
from safe_mcp_opcua.opcua_client import CellClient
from safe_mcp_opcua.proposals import ProposalStore
from safe_mcp_opcua.sim import run


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def start_sim() -> tuple[str, asyncio.Task]:
    url = f"opc.tcp://127.0.0.1:{free_port()}/safe-cell/"
    task = asyncio.create_task(run(url, fault=None, inject=False))
    for _ in range(50):
        await asyncio.sleep(0.2)
        try:
            async with CellClient(url):
                return url, task
        except OSError:
            continue
    raise RuntimeError("simulator did not start")


async def test_propose_approve_execute_on_simulator(tmp_path, policy):
    endpoint, task = await start_sim()
    try:
        await _scenario(endpoint, tmp_path, policy)
    finally:
        task.cancel()


async def _scenario(endpoint, tmp_path, policy):
    async with CellClient(endpoint) as cell:
        gw = Gateway(cell, policy, ProposalStore(tmp_path / "p.json", 60),
                     AuditLog(tmp_path / "a.jsonl"), KillSwitch(tmp_path / "KILL"))
        assert (await gw.list_machines())["machines"] == ["Motor1", "Motor2"]
        status = await gw.get_machine_status("Motor1")
        assert status["State"]["value"] == "Running"
        current = status["SpeedSetpoint"]["value"]
        assert current == 900.0
        r = await gw.propose_setpoint("Motor1", "Speed", 1000, "test")
        gw.proposals.decide(r["proposal_id"], True, "alice")
        out = await gw.execute_proposal(r["proposal_id"])
        assert out["status"] == "executed", out
        assert await cell.read("Motor1", "SpeedSetpoint") == 1000.0
