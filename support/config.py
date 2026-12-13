import os
from dataclasses import dataclass
from functools import lru_cache

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    database_url: str
    api_key: str
    base_url: str
    model: str
    environment: str
    team_key: str
    daily_calls: int
    requests_per_minute: int


@lru_cache
def settings() -> Settings:
    load_dotenv()
    url = os.getenv("DATABASE_URL", "sqlite:///data/support.db")
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+psycopg://", 1)
    elif url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    environment = os.getenv("APP_ENV", "development")
    if environment == "production" and not url.startswith("postgresql+psycopg://"):
        raise ValueError("Production requires a PostgreSQL DATABASE_URL.")
    base_url = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
    if not base_url.startswith("https://"):
        raise ValueError("LLM_BASE_URL must use HTTPS.")
    return Settings(
        database_url=url,
        api_key=os.getenv("LLM_API_KEY") or os.getenv("GROQ_API_KEY", ""),
        base_url=base_url,
        model=os.getenv("LLM_MODEL", "openai/gpt-oss-20b"),
        environment=environment,
        team_key=os.getenv("TEAM_ACCESS_KEY", ""),
        daily_calls=max(1, int(os.getenv("LLM_DAILY_CALL_LIMIT", "800"))),
        requests_per_minute=max(1, int(os.getenv("WORKSPACE_REQUESTS_PER_MINUTE", "8"))),
    )
