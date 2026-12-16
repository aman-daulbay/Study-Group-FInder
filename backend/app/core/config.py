from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Repo root .env, by absolute path, so commands work from any directory.
ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    database_url: str
    test_database_url: str | None = None
    jwt_secret: str = Field(min_length=32)
    jwt_expire_minutes: int = 30

    @field_validator("jwt_secret")
    @classmethod
    def reject_placeholder(cls, v: str) -> str:
        # The .env.example placeholder is public: signing with it lets anyone forge tokens.
        if v.startswith("change-me"):
            raise ValueError("JWT_SECRET is still the .env.example placeholder")
        return v


settings = Settings()
