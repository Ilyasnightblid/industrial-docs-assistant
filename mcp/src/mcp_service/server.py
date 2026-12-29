"""MCP server: three read-only tools over Streamable HTTP, protected by bearer tokens."""

import secrets
from datetime import date

import httpx
import uvicorn
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

from mcp_service import data
from mcp_service.config import Settings


class StaticTokens:
    """Verifies a token against the server configuration. Tokens are never logged."""

    def __init__(self, settings: Settings):
        self._tokens = settings.spaces_by_token()

    async def verify_token(self, token: str) -> AccessToken | None:
        for known, (client, _) in self._tokens.items():
            if secrets.compare_digest(token.encode(), known.encode()):
                return AccessToken(token=token, client_id=client, scopes=[])
        return None


def allowed_spaces(settings: Settings) -> list[str]:
    access = get_access_token()
    if access is None:
        return []
    return settings.spaces_by_token().get(access.token, ("", []))[1]


async def search_passages(settings: Settings, spaces: list[str], query: str, limit: int) -> dict:
    if not spaces:
        return {"passages": []}
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            f"{settings.ai_url}/internal/search",
            headers={"Authorization": f"Bearer {settings.internal_token}"},
            json={"query": query, "limit": max(1, min(limit, 10)), "allowed_space_ids": spaces},
        )
        response.raise_for_status()
    return {
        "passages": [
            {"title": p["title"], "page": p["page_start"], "excerpt": p["content"][:800]}
            for p in response.json()["passages"]
        ]
    }


def build_server(settings: Settings) -> MCPServer:
    server = MCPServer(
        name="industrial-docs",
        instructions="Données fictives. Outils en lecture seule.",
        token_verifier=StaticTokens(settings),
        auth=AuthSettings(
            issuer_url="http://localhost:8001",
            resource_server_url="http://localhost:8001/mcp",
            # Our tokens are static and verified above, not issued for a resource.
            validate_token_resource=False,
        ),
    )

    @server.tool()
    def get_equipment(code: str) -> dict:
        """Name and site of a machine, identified by its code (for example P-204)."""
        return data.get_equipment(settings.database_url, code)

    @server.tool()
    def get_equipment_history(
        code: str, date_from: date | None = None, date_to: date | None = None
    ) -> dict:
        """Interventions of a machine, with breakdown count and total duration in minutes."""
        return data.get_equipment_history(settings.database_url, code, date_from, date_to)

    @server.tool()
    async def search_documents(query: str, limit: int = 5) -> dict:
        """Passages of the technical documents, with title, page and excerpt."""
        return await search_passages(settings, allowed_spaces(settings), query, limit)

    return server


def build_app(settings: Settings):
    hosts = [h.strip() for h in settings.allowed_hosts.split(",")]
    return build_server(settings).streamable_http_app(
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True, allowed_hosts=hosts
        ),
    )


def main() -> None:
    uvicorn.run(build_app(Settings()), host="0.0.0.0", port=8000, access_log=False)


if __name__ == "__main__":
    main()
