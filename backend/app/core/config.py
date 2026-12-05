from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_name: str = "ERP Nexus AI"
    app_env: str = "development"
    database_url: str = "postgresql+psycopg://nexus:nexus@localhost:5432/nexus"
    cors_origins: list[str] = ["http://localhost:3000"]
    session_minutes: int = Field(default=60, ge=1, le=1440)
