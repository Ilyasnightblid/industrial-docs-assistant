"""An independent MCP client (official SDK only, no LangChain) calling the server.

docker compose run --rm mcp python -m mcp_service.demo P-204
"""

import asyncio
import json
import os
import sys

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from mcp_service.config import Settings


async def main(code: str) -> None:
    settings = Settings()
    url = os.environ.get("MCP_URL", "http://mcp:8000/mcp")
    headers = {"Authorization": f"Bearer {settings.mcp_demo_token}"}
    async with httpx2.AsyncClient(headers=headers, timeout=60) as http:
        async with Client(streamable_http_client(url, http_client=http)) as client:
            tools = await client.list_tools()
            print("Outils :", ", ".join(t.name for t in tools.tools))
            for name, arguments in [
                ("get_equipment", {"code": code}),
                (
                    "get_equipment_history",
                    {"code": code, "date_from": "2026-01-01", "date_to": "2026-12-31"},
                ),
                ("search_documents", {"query": f"vibrations {code}", "limit": 3}),
            ]:
                result = await client.call_tool(name, arguments)
                print(f"\n== {name} {json.dumps(arguments, ensure_ascii=False)}")
                print(result.content[0].text)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "P-204"))
