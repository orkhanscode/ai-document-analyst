from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    supabase_url: str
    supabase_anon_key: str
    supabase_service_role_key: str
    database_url: str

    openai_api_key: str
    openai_embedding_model: str = "text-embedding-3-small"
    openai_embedding_dimensions: int = Field(default=1536, ge=1536, le=1536)
    openai_chat_model: str = "gpt-4.1-mini"
    openai_grounding_model: str = "gpt-4.1-mini"
    openai_agent_request_limit: int = Field(default=8, ge=1, le=20)
    agent_timeout_seconds: int = Field(default=120, ge=10, le=120)
    retrieval_candidate_k: int = Field(default=40, ge=1, le=100)
    retrieval_top_k: int = Field(default=6, ge=1, le=10)
    environment: Literal["development", "production"] = "development"
    allowed_origins: str = "http://localhost:5173"

    @model_validator(mode="after")
    def production_configuration(self):
        if self.environment == "production":
            for name in (
                "supabase_url",
                "supabase_anon_key",
                "supabase_service_role_key",
                "database_url",
                "openai_api_key",
            ):
                value = getattr(self, name).lower()
                if not value.strip() or any(
                    marker in value
                    for marker in (
                        "your-project",
                        "your-password",
                        "your-anon",
                        "your-service",
                        "your-openai",
                        "your-api",
                        "sk-your",
                        "placeholder",
                    )
                ):
                    raise ValueError(
                        f"Configure a real {name} before production startup"
                    )
        return self

    @property
    def sqlalchemy_database_url(self) -> str:
        """Use the installed psycopg v3 driver for Supabase connection strings."""
        if self.database_url.startswith("postgresql://"):
            return self.database_url.replace(
                "postgresql://", "postgresql+psycopg://", 1
            )
        if self.database_url.startswith("postgres://"):
            return self.database_url.replace("postgres://", "postgresql+psycopg://", 1)
        return self.database_url

    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.allowed_origins.split(",")
            if origin.strip()
        ]


settings = Settings()
