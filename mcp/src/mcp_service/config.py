from pydantic_settings import BaseSettings, SettingsConfigDict

MAINTENANCE_SPACE = "00000000-0000-0000-0000-000000000001"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_ignore_empty=True)

    database_url: str = "postgresql://mcp_user:dev-only-mcp@postgres:5432/docs"
    ai_url: str = "http://ai:8000"
    internal_token: str = "dev-only-internal-token-change-me-0000"
    # Token of an external client: it reads one space.
    mcp_demo_token: str = "dev-only-mcp-demo-token-change-me-000"
    # Token of the agent: equipment tools only, the agent searches documents in-process.
    mcp_agent_token: str = "dev-only-mcp-agent-token-change-me-00"
    allowed_hosts: str = "mcp:8000,localhost:8001,127.0.0.1:8001"

    def spaces_by_token(self) -> dict[str, tuple[str, list[str]]]:
        """Server configuration decides what a token reads; a tool never receives identity."""
        return {
            self.mcp_demo_token: ("demo", [MAINTENANCE_SPACE]),
            self.mcp_agent_token: ("agent", []),
        }
