from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_ignore_empty=True)

    database_url: str = "postgresql://worker_user:dev-only-worker@postgres:5432/docs"
    ai_url: str = "http://ai:8000"
    internal_token: str = "dev-only-internal-token-change-me-0000"
    embedding_model: str = "BAAI/bge-m3"
    storage_dir: str = "/files"
    poll_seconds: float = 2.0
    max_attempts: int = 3
    parse_timeout_seconds: int = 300
