"""Settings, read from environment variables or a .env file."""
import os

from pydantic_settings import BaseSettings, SettingsConfigDict

# Pydantic AI checks for updates online by default. Turn that off: no outside calls.
os.environ.setdefault("PYDANTIC_AI_NO_VERSION_CHECK", "1")
os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Leave OLLAMA_BASE_URL empty to run without an LLM (rules-only mode).
    ollama_base_url: str = ""
    ollama_model: str = "qwen2.5:3b"
    llm_timeout_seconds: float = 60
    llm_max_tokens: int = 420
    cache_size: int = 256
    static_dir: str = "static"


settings = Settings()
