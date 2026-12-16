"""Settings, read from environment variables or the .env file."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    llm_provider: str = "mock"
    fallback_provider: str = "none"

    anthropic_api_key: str = ""
    claude_model: str = "claude-haiku-5-5"
    claude_price_in: float = 0.10
    claude_price_out: float = 0.50

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    gemini_price_in: float = 0.0
    gemini_price_out: float = 0.0

    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_price_in: float = 0.0
    groq_price_out: float = 0.0

    usd_inr: float = 85.0

    storage: str = "memory"
    database_url: str = ""
    embedder: str = "hash"

    api_key: str = "change-me-long-random-string"
    booking_url: str = "https://calendly.com/rootcare-demo/free-consult"
    cors_origins: str = "http://localhost:3000"

    demo_max_per_session: int = 20
    demo_max_per_day: int = 200

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
