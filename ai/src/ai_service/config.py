from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_ignore_empty=True)

    database_url: str = "postgresql://ai_user:dev-only-ai@postgres:5432/docs"
    internal_token: str = "dev-only-internal-token-change-me-0000"
    embedding_model: str = "BAAI/bge-m3"
    llm_fake: bool = True
    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str | None = None
    llm_max_output_tokens: int = 700
    top_k: int = 5
    search_mode: str = "hybrid"  # "vector" or "hybrid"; "rerank" when the reranker is enabled
    reranker_enabled: bool = False
    reranker_model: str = "BAAI/bge-reranker-v2-m3"
    evidence_threshold: float = 0.0
    # Equipment tools of the agent. An empty URL disables them.
    mcp_url: str = ""
    mcp_agent_token: str = "dev-only-mcp-agent-token-change-me-00"
