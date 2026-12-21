from functools import lru_cache
import os
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]


def normalize_database_url(url: str) -> str:
    """Ensure PostgreSQL URLs use the installed psycopg v3 SQLAlchemy driver."""
    if not url:
        return url
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://") and "+psycopg" not in url:
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Kotoba AI"
    APP_ENV: Literal["development", "staging", "production", "test"] = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:8081"

    JWT_SECRET_KEY: str = Field(min_length=16)
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 43200  # 30 days

    DATABASE_URL: str = ""
    POSTGRES_URL: str = ""
    ADMIN_EMAILS: str = ""

    UPLOAD_DIR: str = str(ROOT_DIR / "uploads")
    MAX_UPLOAD_MB: int = 100

    AI_PROVIDER: Literal["openai", "gemini", "anthropic", "none"] = "none"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.0-flash"

    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_MODEL: str = "claude-3-5-sonnet-latest"

    TTS_PROVIDER: Literal["browser", "openai"] = "browser"
    STT_PROVIDER: Literal["browser", "openai"] = "browser"
    OPENAI_TTS_VOICE: str = "alloy"

    OCR_ENGINE: Literal["auto", "apple_vision", "tesseract"] = "auto"
    OCR_DPI: int = 220

    AI_RATE_LIMIT_PER_MINUTE: int = 30
    INGESTION_RATE_LIMIT_PER_MINUTE: int = 10

    @field_validator("UPLOAD_DIR")
    @classmethod
    def resolve_upload_dir(cls, v: str) -> str:
        if os.environ.get("VERCEL"):
            return "/tmp/kotoba-uploads"
        p = Path(v)
        if not p.is_absolute():
            p = ROOT_DIR / p
        return str(p.resolve())

    @property
    def sqlalchemy_database_url(self) -> str:
        raw = self.DATABASE_URL or self.POSTGRES_URL
        if not raw:
            raise RuntimeError("DATABASE_URL (or POSTGRES_URL) must be configured.")
        return normalize_database_url(raw)

    @property
    def admin_emails_set(self) -> set[str]:
        return {e.strip().lower() for e in self.ADMIN_EMAILS.split(",") if e.strip()}

    @property
    def cors_origins_list(self) -> list[str]:
        origins = [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]
        for env_key in ("VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
            host = os.environ.get(env_key, "").strip()
            if host:
                origin = host if host.startswith("http") else f"https://{host}"
                if origin not in origins:
                    origins.append(origin)
        return origins

    @property
    def active_ai_provider(self) -> str | None:
        if self.AI_PROVIDER == "openai" and self.OPENAI_API_KEY:
            return "openai"
        if self.AI_PROVIDER == "gemini" and self.GEMINI_API_KEY:
            return "gemini"
        if self.AI_PROVIDER == "anthropic" and self.ANTHROPIC_API_KEY:
            return "anthropic"
        # Auto-detect if a key is provided even if AI_PROVIDER was left as none
        if self.OPENAI_API_KEY:
            return "openai"
        if self.GEMINI_API_KEY:
            return "gemini"
        if self.ANTHROPIC_API_KEY:
            return "anthropic"
        return None


@lru_cache
def get_settings() -> Settings:
    return Settings()
