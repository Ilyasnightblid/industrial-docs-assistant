import asyncio

from mcp import Client
from starlette.testclient import TestClient

from mcp_service.config import MAINTENANCE_SPACE, Settings
from mcp_service.server import StaticTokens, build_app, build_server, search_passages

settings = Settings(mcp_demo_token="demo", mcp_agent_token="agent")


def test_only_configured_tokens_are_accepted():
    verifier = StaticTokens(settings)
    assert asyncio.run(verifier.verify_token("demo")).client_id == "demo"
    assert asyncio.run(verifier.verify_token("other")) is None


def test_requests_without_a_valid_token_are_rejected():
    with TestClient(build_app(settings), base_url="http://mcp:8000") as client:
        body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
        assert client.post("/mcp", json=body).status_code == 401
        bad = {"Authorization": "Bearer other"}
        assert client.post("/mcp", json=body, headers=bad).status_code == 401


def test_tokens_map_to_fixed_spaces():
    spaces = settings.spaces_by_token()
    assert spaces["demo"][1] == [MAINTENANCE_SPACE] and spaces["agent"][1] == []


def test_no_tool_takes_an_identity_or_a_space():
    async def arguments():
        async with Client(build_server(settings)) as client:
            tools = (await client.list_tools()).tools
            return {t.name: set(t.input_schema["properties"]) for t in tools}

    assert asyncio.run(arguments()) == {
        "get_equipment": {"code"},
        "get_equipment_history": {"code", "date_from", "date_to"},
        "search_documents": {"query", "limit"},
    }


def test_search_without_space_returns_nothing():
    assert asyncio.run(search_passages(settings, [], "pompe", 5)) == {"passages": []}
