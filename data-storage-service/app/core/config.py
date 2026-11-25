from functools import lru_cache
from pathlib import Path

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    credentials_file: Path = Path("/secrets/credentials.json")
    google_drive_folder_id: str = Field(...)

    data_dir: Path = Path("/data")
    log_level: str = "INFO"

    @computed_field
    @property
    def processed_dir(self) -> Path:
        return self.data_dir / "processed"

    @property
    def group_data_file(self) -> Path:
        return self.processed_dir / "group_data.json"

    @property
    def topic_data_file(self) -> Path:
        return self.processed_dir / "topic_data.json"

    @property
    def schedule_data_file(self) -> Path:
        return self.processed_dir / "schedule_data.json"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]


settings = get_settings()
