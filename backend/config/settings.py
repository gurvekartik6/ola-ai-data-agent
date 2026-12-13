"""Validated, immutable application configuration."""
from functools import lru_cache
from pathlib import Path
from typing import Literal
from pydantic import SecretStr, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "DataHelm AI"
    app_env: Literal["development","testing","production"] = "development"
    debug: bool = False
    database_url: SecretStr
    workspace_database_url: SecretStr | None = None
    google_api_key: SecretStr | None = None
    gemini_model: str | None = None
    registration_code: SecretStr | None = None
    session_hours: int = Field(default=12, ge=1, le=168)
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_user: str | None = None
    smtp_password: SecretStr | None = None
    smtp_from: str | None = None
    # Accept old local configuration during migration; APP_TOKEN is never used.
    app_token: SecretStr | None = Field(default=None, exclude=True)
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env",
        env_ignore_empty=True, frozen=True, hide_input_in_errors=True
    )

    @model_validator(mode="after")
    def production_guard(self):
        if self.app_env == "production" and (
            self.debug or not self.workspace_database_url or not self.registration_code
            or len(self.registration_code.get_secret_value()) < 24
        ):
            raise ValueError("Production requires debug disabled, workspace database and strong registration code.")
        return self

@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
