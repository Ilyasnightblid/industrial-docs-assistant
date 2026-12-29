"""Equipment tools of the agent, served by the MCP server and read through langchain.mcp."""

import json
from datetime import date
from typing import Any

from fastmcp import Client
from langchain.mcp import MCPAdapter
from langchain_core.tools import BaseTool


class McpEquipmentTools:
    def __init__(self, target: Any, token: str | None = None):
        """`target` is the server URL (or an in-memory server in tests)."""
        self._target = target
        self._token = token

    async def lookup(
        self, code: str, date_from: date | None, date_to: date | None
    ) -> dict[str, Any]:
        client = Client(self._target, auth=self._token) if self._token else Client(self._target)
        # One connection for the whole lookup.
        async with MCPAdapter(client) as adapter:
            tools = {tool.name: tool for tool in await adapter.list_tools()}
            equipment = await _call(tools["get_equipment"], {"code": code})
            if not equipment.get("found"):
                return equipment
            history = await _call(
                tools["get_equipment_history"],
                {
                    "code": code,
                    "date_from": date_from.isoformat() if date_from else None,
                    "date_to": date_to.isoformat() if date_to else None,
                },
            )
        return {**equipment, **history}


async def _call(tool: BaseTool, args: dict) -> dict:
    """Invoke as a tool call, so that errors and the structured result are both visible."""
    message = await tool.ainvoke(
        {"type": "tool_call", "id": tool.name, "name": tool.name, "args": args}
    )
    if message.status == "error":
        raise RuntimeError(f"tool {tool.name} failed")
    if message.artifact:
        return message.artifact["structured_content"]
    content = message.content
    if isinstance(content, list):
        content = "".join(block.get("text", "") for block in content if isinstance(block, dict))
    return json.loads(content)
