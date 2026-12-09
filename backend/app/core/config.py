from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    supabase_url: str
    supabase_anon_key: str
    supabase_service_role_key: str
    supabase_storage_bucket: str = "documents"
    embeddings_provider: str = "openai-compatible"
    embeddings_api_base: str
    embeddings_api_key: str
    embeddings_model: str
    embeddings_dimensions: int = 768
    monthly_usage_limit: int = 100
    daily_usage_limit: int = 0
    llm_provider: str = "openai-compatible"
    llm_api_base: str
    llm_api_key: str
    llm_model: str
    llm_fallback_model: str | None = None
    max_upload_bytes: int = 25 * 1024 * 1024
    allowed_frontend_origins: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001,http://127.0.0.1:3001"
    chat_rate_limit_per_minute: int = 30
    upload_rate_limit_per_hour: int = 30


@lru_cache
def get_settings() -> Settings:
    return Settings()
