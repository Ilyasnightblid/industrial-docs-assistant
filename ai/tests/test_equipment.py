"""The agent's MCP adapter against an in-memory server with the same tool names."""

import asyncio
from datetime import date

from fastmcp import FastMCP

from ai_service.equipment import McpEquipmentTools

server = FastMCP("fake")


@server.tool()
def get_equipment(code: str) -> dict:
    if code != "P-204":
        return {"found": False, "code": code}
    return {"found": True, "code": code, "site": "Atelier A"}


@server.tool()
def get_equipment_history(
    code: str, date_from: str | None = None, date_to: str | None = None
) -> dict:
    return {"found": True, "code": code, "date_from": date_from, "breakdown_count": 3}


def lookup(code):
    tools = McpEquipmentTools(server)
    return asyncio.run(tools.lookup(code, date(2026, 1, 1), None))


def test_machine_and_history_are_merged():
    result = lookup("P-204")
    assert result["site"] == "Atelier A"
    assert result["breakdown_count"] == 3 and result["date_from"] == "2026-01-01"


def test_unknown_machine_does_not_ask_for_history():
    assert lookup("Z-999") == {"found": False, "code": "Z-999"}
