"""Turn the tools of an MCP session into LangChain tools for the graph.

A small bridge written against the MCP Python SDK 2.x, so the agent talks to the gateway
over the real protocol, exactly as any other MCP client would.
"""

from __future__ import annotations

from typing import Any

from langchain_core.tools import BaseTool, StructuredTool
from mcp import ClientSession


def _text(result: Any) -> str:
    parts = [getattr(c, "text", "") for c in result.content]
    return "\n".join(p for p in parts if p)


async def load_tools(session: ClientSession) -> list[BaseTool]:
    listed = await session.list_tools()
    tools: list[BaseTool] = []
    for t in listed.tools:
        async def call(_name: str = t.name, **kwargs: Any) -> str:
            return _text(await session.call_tool(_name, kwargs))

        tools.append(StructuredTool.from_function(
            coroutine=call,
            name=t.name,
            description=t.description or t.name,
            args_schema=t.input_schema or {"type": "object", "properties": {}},
        ))
    return tools
