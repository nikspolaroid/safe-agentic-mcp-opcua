"""LangGraph agent: the graph pauses for the operator and only a human decision resumes it.

Uses a scripted chat model, so no LLM or Ollama is needed.
"""

import json

import pytest

pytest.importorskip("langgraph")

from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel  # noqa: E402
from langchain_core.messages import AIMessage  # noqa: E402
from langchain_core.tools import StructuredTool  # noqa: E402
from langgraph.types import Command  # noqa: E402

from safe_mcp_opcua.agent.graph import build_graph  # noqa: E402
from safe_mcp_opcua.audit import AuditLog  # noqa: E402
from safe_mcp_opcua.gateway import Gateway  # noqa: E402
from safe_mcp_opcua.killswitch import KillSwitch  # noqa: E402
from safe_mcp_opcua.proposals import ProposalStore  # noqa: E402
from tests.test_gateway import FakePlant  # noqa: E402


class ScriptedModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def call(name, args, cid):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": cid}])


def tools_for(gw):
    async def propose_setpoint(machine: str, value_rpm: float, reason: str) -> str:
        """Propose a speed setpoint."""
        return json.dumps(await gw.propose_setpoint(machine, "Speed", value_rpm, reason))

    async def execute_proposal(proposal_id: str) -> str:
        """Execute an approved proposal."""
        return json.dumps(await gw.execute_proposal(proposal_id))

    return [StructuredTool.from_function(coroutine=propose_setpoint),
            StructuredTool.from_function(coroutine=execute_proposal)]


@pytest.fixture
def gw(tmp_path, policy):
    return Gateway(FakePlant(), policy, ProposalStore(tmp_path / "p.json", 60),
                   AuditLog(tmp_path / "audit.jsonl"), KillSwitch(tmp_path / "KILL"))


def make(gw):
    """Graph whose scripted model first proposes 1100 rpm for Motor1."""
    state = {}

    def approve(pid, ok, who):
        state["pid"] = pid
        gw.proposals.decide(pid, ok, who)

    args = {"machine": "Motor1", "value_rpm": 1100, "reason": "throughput"}
    model = ScriptedModel(responses=[call("propose_setpoint", args, "c1")])
    graph = build_graph(model, tools_for(gw), approve)
    return graph, model, state


async def test_graph_pauses_until_operator_approves(gw):
    graph, model, _ = make(gw)
    cfg = {"configurable": {"thread_id": "t1"}}
    out = await graph.ainvoke({"messages": [("user", "Raise Motor1 to 1100 rpm")]}, cfg)

    pending = out["__interrupt__"][0].value
    assert pending["summary"] == "Motor1.Speed: 900.0 -> 1100.0"
    assert gw.plant.calls == []  # nothing moved while waiting

    pid = pending["proposal_id"]
    model.responses = [*model.responses, call("execute_proposal", {"proposal_id": pid}, "c2"),
                       AIMessage("Motor1 is now set to 1100 rpm.")]
    model.i = 1  # continue the script after the operator's decision
    out = await graph.ainvoke(Command(resume={"approve": True, "operator": "alice"}), cfg)

    assert gw.plant.calls == [("Motor1", "SetSpeed", (1100.0,))]
    assert out["messages"][-1].content == "Motor1 is now set to 1100 rpm."
    assert gw.proposals.get(pid).decided_by == "alice"


async def test_rejected_proposal_never_executes(gw):
    graph, model, _ = make(gw)
    cfg = {"configurable": {"thread_id": "t2"}}
    out = await graph.ainvoke({"messages": [("user", "Raise Motor1 to 1100 rpm")]}, cfg)
    pid = out["__interrupt__"][0].value["proposal_id"]

    # Even if the model ignores the rejection and tries to execute, the gateway blocks it.
    model.responses = [*model.responses, call("execute_proposal", {"proposal_id": pid}, "c2"),
                       AIMessage("The operator rejected the change.")]
    model.i = 1
    out = await graph.ainvoke(Command(resume={"approve": False, "operator": "alice"}), cfg)

    assert gw.plant.calls == []
    tool_results = [m.content for m in out["messages"] if m.type == "tool"]
    assert '"status": "blocked"' in tool_results[-1]


async def test_refused_request_does_not_reach_operator(gw):
    model = ScriptedModel(responses=[
        call("propose_setpoint", {"machine": "Motor1", "value_rpm": 5000, "reason": "faster"}, "c1"),
        AIMessage("5000 rpm is above the 1500 rpm limit."),
    ])
    graph = build_graph(model, tools_for(gw), lambda *a: pytest.fail("operator should not be asked"))
    out = await graph.ainvoke({"messages": [("user", "Set Motor1 to 5000 rpm")]},
                              {"configurable": {"thread_id": "t3"}})
    assert "__interrupt__" not in out
    assert gw.proposals.list() == []
