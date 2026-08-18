from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    app_bind_host: str = "127.0.0.1"
    app_port: int = 17860
    database_url: str = "sqlite:///./data/aivideo.db"
    redis_url: str = "redis://localhost:6379/0"
    asset_root: Path = Path("data/assets")
    output_root: Path = Path("data/outputs")
    secret_root: Path = Path("data/secrets")
    csv_import_root: Path = Path("temp")

    image_provider: str = "openai_compatible"
    image_api_key: str = ""
    image_base_url: str = "https://api.openai.com/v1"
    image_model_name: str = "image2"
    video_provider: str = "minimax"
    video_api_key: str = ""
    video_base_url: str = "https://api.minimax.chat/v1"
    video_model_name: str = "M3"
    voice_provider: str = "open_source_voice"
    voice_mode: Literal["api", "local"] = "local"
    voice_api_key: str = ""
    voice_base_url: str = "http://localhost:8001"
    voice_model_name: str = ""

    max_image_concurrency: int = Field(default=2, ge=1)
    max_video_concurrency: int = Field(default=2, ge=1)
    max_daily_cost_usd: float = Field(default=50, ge=0)
    temp_retention_days: int = Field(default=7, ge=0)
    failed_asset_retention_days: int = Field(default=30, ge=0)
    job_lease_seconds: int = Field(default=120, ge=30)

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    def ensure_directories(self) -> None:
        paths = (
            self.asset_root / "original",
            self.asset_root / "processed",
            self.asset_root / "generated",
            self.output_root / "preview",
            self.output_root / "final",
            self.secret_root,
            self.csv_import_root,
        )
        for path in paths:
            path.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
