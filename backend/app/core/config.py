"""Application configuration.

Settings are read from environment variables and an optional ``backend/.env``
file.  We deliberately keep a safe local default (SQLite) so the project runs
on a fresh machine without PostgreSQL, while still supporting PostgreSQL by
simply setting ``DATABASE_URL``.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> parents[3] is the project root.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = PROJECT_ROOT / "backend"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "AI-Powered Healthcare Recommendation Platform"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = True
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"

    # Security / auth
    secret_key: str = "dev-insecure-secret-change-me"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # Database.  SQLite by default; set DATABASE_URL for PostgreSQL, e.g.
    # postgresql+psycopg2://user:pass@localhost:5432/healthcare
    database_url: str = f"sqlite:///{(PROJECT_ROOT / 'data' / 'dev.db').as_posix()}"
    auto_create_tables: bool = True
    seed_demo_on_startup: bool = False

    # CORS (browser clients)
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # File storage
    upload_dir: Path = PROJECT_ROOT / "data" / "uploads"
    max_upload_mb: int = 10

    # Recommendation engine
    engine_default_backend: str = "numpy"
    engine_cpp_binary: Path = PROJECT_ROOT / "recommendation_engine" / "cpp" / "build" / "recommend.exe"

    # Embeddings: "hashing" (offline, default) or "sentence_transformers" (optional)
    embedding_provider: str = "hashing"
    embedding_dimension: int = 256
    embedding_model: str = "all-MiniLM-L6-v2"

    # AI assistant provider: "mock" (default, offline) or "openai_compatible"
    llm_provider: str = "mock"
    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str = "gpt-4o-mini"

    # OCR: optional explicit Tesseract path
    tesseract_cmd: str | None = None

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_cors_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @property
    def is_production(self) -> bool:
        return self.environment.lower() in {"production", "prod"}


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (one per process)."""
    return Settings()
