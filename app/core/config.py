from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore", case_sensitive=False)

    app_name: str = "Pilot API"
    app_env: Literal["dev", "test", "uat", "prod"] = "dev"
    database_url: str = "sqlite+aiosqlite:///./data/pilot.db"
    auto_create_db: bool = True
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])
    max_input_tokens: int = Field(default=8000, ge=256, le=8000)
    dev_mock_token: str = ""
    dev_user_id: str = "demo-user"
    dev_user_role: str = "ACCOUNT_MANAGER"

    entra_issuer: str = ""
    entra_audience: str = ""
    entra_jwks_url: str = ""
    entra_roles_claim: str = "roles"

    azure_openai_endpoint: str = ""
    azure_openai_api_key: str = ""
    azure_openai_deployment: str = ""
    azure_openai_api_version: str = "2024-10-21"
    azure_openai_use_managed_identity: bool = False
    azure_openai_zdr_enabled: bool = False

    azure_search_endpoint: str = ""
    azure_search_index: str = ""
    azure_search_api_key: str = ""
    azure_search_vector_field: str = "embedding"
    azure_search_dimensions: int = Field(default=192, ge=8, le=4096)

    azure_monitor_connection_string: str = ""
    azure_content_safety_endpoint: str = ""
    azure_content_safety_key: str = ""

    rate_limit_per_minute: int = Field(default=60, ge=1, le=10000)
    retrieval_score_threshold: float = Field(default=0.08, ge=0, le=1)
    data_dir: Path = Path("./data")
    logs_dir: Path = Path("./logs")

    @model_validator(mode="after")
    def validate_environment(self) -> "Settings":
        if self.app_env not in {"uat", "prod"}:
            return self
        entra_missing = [
            name for name, value in {
                "ENTRA_ISSUER": self.entra_issuer,
                "ENTRA_AUDIENCE": self.entra_audience,
                "ENTRA_JWKS_URL": self.entra_jwks_url,
            }.items() if not value
        ]
        if entra_missing:
            raise ValueError("UAT/production requires Entra configuration: " + ", ".join(entra_missing))
        if self.dev_mock_token:
            raise ValueError("DEV_MOCK_TOKEN must be empty outside dev/test")
        if self.auto_create_db:
            raise ValueError("AUTO_CREATE_DB must be false in UAT/production; run Alembic migrations instead")
        if not self.database_url.startswith("postgresql+asyncpg://"):
            raise ValueError("UAT/production requires Azure PostgreSQL with asyncpg")
        azure_missing = [
            name for name, value in {
                "AZURE_OPENAI_ENDPOINT": self.azure_openai_endpoint,
                "AZURE_OPENAI_DEPLOYMENT": self.azure_openai_deployment,
                "AZURE_SEARCH_ENDPOINT": self.azure_search_endpoint,
                "AZURE_SEARCH_INDEX": self.azure_search_index,
                "AZURE_CONTENT_SAFETY_ENDPOINT": self.azure_content_safety_endpoint,
                "AZURE_CONTENT_SAFETY_KEY": self.azure_content_safety_key,
                "AZURE_MONITOR_CONNECTION_STRING": self.azure_monitor_connection_string,
            }.items() if not value
        ]
        if azure_missing:
            raise ValueError("UAT/production requires Azure services: " + ", ".join(azure_missing))
        if not (self.azure_openai_api_key or self.azure_openai_use_managed_identity):
            raise ValueError("Configure Azure OpenAI managed identity or API key")
        if not self.azure_openai_zdr_enabled:
            raise ValueError("Enable the approved Azure OpenAI ZDR deployment in UAT/production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
