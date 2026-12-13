"""Validated, immutable application configuration."""
from functools import lru_cache
from pathlib import Path
from typing import Literal
from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "DataHelm AI"
    app_env: Literal["development", "testing", "production"] = "development"
    debug: bool = False
    database_url: SecretStr
    google_api_key: SecretStr | None = None
    gemini_model: str | None = None
    app_token: SecretStr | None = None
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env",
        env_ignore_empty=True, frozen=True, hide_input_in_errors=True
    )

    @model_validator(mode="after")
    def production_guard(self):
        if self.app_env == "production" and (
            self.debug or not self.app_token or len(self.app_token.get_secret_value()) < 32
        ):
            raise ValueError("Production requires debug disabled and a strong application token.")
        return self

@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
