from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = Field("gemini-3.8-flash", pattern=r"^(models/)?[a-zA-Z0-9_.-]+$")
    max_agent_iterations: int = Field(8, ge=1, le=30)
    max_tool_calls: int = Field(15, ge=1, le=60)
    max_retries: int = Field(2, ge=0, le=5)
    request_timeout: float = Field(60, gt=0, le=300)
    agent_timeout: float = Field(120, gt=0, le=600)
    max_history_messages: int = Field(20, ge=2, le=100)
    database_url: str = "sqlite:///./data/smartbuy.db"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    @field_validator("database_url")
    @classmethod
    def sqlite_only(cls, value: str) -> str:
        if make_url(value).drivername not in {"sqlite", "sqlite+pysqlite"}:
            raise ValueError("Use a SQLite database URL.")
        return value

    @property
    def api_key(self) -> str:
        value = self.gemini_api_key.get_secret_value().strip()
        return "" if value == "your_api_key_here" else value
