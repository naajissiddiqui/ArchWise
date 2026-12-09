"""Application configuration and logging setup for ArchWise (Neon PostgreSQL + Gemini)."""

import hashlib
import logging
import os
from functools import lru_cache
from urllib.parse import quote_plus

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Google Gemini configuration
    google_api_key: str = Field(default="", alias="GOOGLE_API_KEY")
    gemini_model: str = Field(default="gemini-3.5-flash-lite", alias="GEMINI_MODEL")
    gemini_temperature: float = Field(default=0.2, alias="GEMINI_TEMPERATURE")

    # Application settings
    app_name: str = Field(default="ArchWise", alias="APP_NAME")
    app_env: str = Field(default="development", alias="APP_ENV")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    api_host: str = Field(default="127.0.0.1", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")
    api_base_url: str = Field(default="http://127.0.0.1:8000", alias="API_BASE_URL")

    # Neon PostgreSQL configuration
    database_url: str = Field(default="", alias="DATABASE_URL")
    langgraph_checkpoint_db_url: str = Field(default="", alias="LANGGRAPH_CHECKPOINT_DB_URL")
    pghost: str = Field(default="", alias="PGHOST")
    pgport: int = Field(default=5432, alias="PGPORT")
    pgdatabase: str = Field(default="archwise", alias="PGDATABASE")
    pguser: str = Field(default="", alias="PGUSER")
    pgpassword: str = Field(default="", alias="PGPASSWORD")
    db_ssl_mode: str = Field(default="require", alias="DB_SSL_MODE")
    db_pool_min_size: int = Field(default=1, alias="DB_POOL_MIN_SIZE")
    db_pool_max_size: int = Field(default=10, alias="DB_POOL_MAX_SIZE")
    db_pool_timeout: float = Field(default=30.0, alias="DB_POOL_TIMEOUT")

    # Workflow controls
    max_revisions: int = Field(default=3, alias="MAX_REVISIONS")
    llm_max_retries: int = Field(default=3, alias="LLM_MAX_RETRIES")
    mock_mode: bool = Field(default=False, alias="ARCHWISE_MOCK_MODE")

    # Serverless / deployment detection
    vercel: bool = Field(default=False, alias="VERCEL")
    vercel_env: str = Field(default="", alias="VERCEL_ENV")

    # Optional LangSmith observability
    langchain_tracing_v2: bool = Field(default=False, alias="LANGCHAIN_TRACING_V2")
    langchain_api_key: str = Field(default="", alias="LANGCHAIN_API_KEY")
    langchain_project: str = Field(default="archwise", alias="LANGCHAIN_PROJECT")

    # JWT authentication configuration
    jwt_secret_key: str = Field(default="", alias="JWT_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    jwt_access_token_expire_minutes: int = Field(
        default=10080, alias="JWT_ACCESS_TOKEN_EXPIRE_MINUTES"
    )
    default_admin_email: str = Field(
        default="naajis@gmail.com", alias="ARCHWISE_DEFAULT_USER_EMAIL"
    )
    default_admin_password: str = Field(
        default="Naajis@123", alias="ARCHWISE_DEFAULT_USER_PASSWORD"
    )
    default_admin_name: str = Field(
        default="Naajis", alias="ARCHWISE_DEFAULT_USER_NAME"
    )

    @property
    def has_api_key(self) -> bool:
        """Return True if a non-placeholder Google API key is configured."""
        key = self.google_api_key.strip()
        return bool(key) and key != "your_gemini_api_key_here"

    @property
    def is_serverless(self) -> bool:
        """Return True when running inside Vercel's serverless runtime."""
        return bool(self.vercel or self.vercel_env or os.getenv("VERCEL") or os.getenv("VERCEL_ENV"))

    @property
    def effective_database_url(self) -> str:
        """Resolve and normalize the PostgreSQL DSN from DATABASE_URL or PG* variables."""
        raw = self.database_url.strip() or self.langgraph_checkpoint_db_url.strip()
        if raw:
            if raw.startswith("postgres://"):
                raw = "postgresql://" + raw[len("postgres://") :]
            if "USER:PASSWORD@ep-your-endpoint" in raw:
                return ""
            if "sslmode=" not in raw and self.db_ssl_mode:
                sep = "&" if "?" in raw else "?"
                raw = f"{raw}{sep}sslmode={self.db_ssl_mode}"
            return raw

        if self.pghost and self.pguser and self.pgdatabase:
            user = quote_plus(self.pguser)
            pwd = quote_plus(self.pgpassword)
            auth = f"{user}:{pwd}" if pwd else user
            dsn = f"postgresql://{auth}@{self.pghost}:{self.pgport}/{self.pgdatabase}"
            if self.db_ssl_mode:
                dsn = f"{dsn}?sslmode={self.db_ssl_mode}"
            return dsn

        return ""

    @property
    def effective_jwt_secret(self) -> str:
        """Resolve the signing secret from JWT_SECRET_KEY or derive a stable deployment key."""
        configured = self.jwt_secret_key.strip()
        if configured and configured != "change_me_to_a_long_random_secret":
            return configured
        material = "|".join(
            part
            for part in (
                self.effective_database_url,
                self.google_api_key.strip(),
                self.app_name,
            )
            if part
        )
        return hashlib.sha256(f"archwise-jwt-v1::{material}".encode("utf-8")).hexdigest()

    @property
    def has_database_url(self) -> bool:
        """Return True when a valid PostgreSQL connection string is configured."""
        return bool(self.effective_database_url)

    def configure_langsmith(self) -> None:
        """Propagate LangSmith tracing flags into process environment when enabled."""
        if self.langchain_tracing_v2 and self.langchain_api_key:
            os.environ["LANGCHAIN_TRACING_V2"] = "true"
            os.environ["LANGCHAIN_API_KEY"] = self.langchain_api_key
            os.environ["LANGCHAIN_PROJECT"] = self.langchain_project


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    settings = Settings()
    settings.configure_langsmith()
    return settings


def configure_logging(level: str | None = None) -> None:
    """Configure application-wide structured logging."""
    resolved_level = (level or get_settings().log_level).upper()
    logging.basicConfig(
        level=getattr(logging, resolved_level, logging.INFO),
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        force=True,
    )
