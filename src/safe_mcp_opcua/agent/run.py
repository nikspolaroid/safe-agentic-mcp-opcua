"""Interactive runner: chat with the agent; approve or reject its proposals as the operator.

    safe-mcp-agent                       # local model through Ollama
    OLLAMA_MODEL=qwen2.5:7b safe-mcp-agent

The runner starts the MCP gateway as a subprocess (stdio) and talks to it over MCP.
"""

from __future__ import annotations

import asyncio
import getpass
import os
import uuid

from langgraph.types import Command
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from .. import config, operator
from .graph import build_graph
from .mcp_tools import load_tools


def make_model():
    from langchain_ollama import ChatOllama

    return ChatOllama(model=os.getenv("OLLAMA_MODEL", "qwen2.5:7b"), temperature=0)


def ask_operator(request: dict) -> dict:
    print(f"\n[APPROVAL NEEDED] {request['proposal_id']}: {request['summary']} "
          f"(expires in {request.get('expires_in_s')} s)")
    answer = input("Approve? [y/N] ").strip().lower()
    return {"approve": answer in ("y", "yes"), "operator": getpass.getuser()}


async def chat() -> None:
    settings = config.load()
    params = StdioServerParameters(command="safe-mcp-opcua", env=dict(os.environ))
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        tools = await load_tools(session)
        graph = build_graph(
            make_model(), tools,
            approve=lambda pid, ok, who: operator.decide(settings, pid, ok, who),
        )
        cfg = {"configurable": {"thread_id": str(uuid.uuid4())}}
        print("Agent ready. Ask about the cell, or type 'quit'.")
        while (text := input("\nYou: ").strip()) not in ("quit", "exit"):
            payload: object = {"messages": [("user", text)]}
            while True:
                result = await graph.ainvoke(payload, cfg)
                pending = result.get("__interrupt__")
                if not pending:
                    break
                payload = Command(resume=ask_operator(pending[0].value))
            print(f"\nAgent: {result['messages'][-1].content}")


def main() -> None:
    asyncio.run(chat())


if __name__ == "__main__":
    main()
