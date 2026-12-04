from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Настройки сервиса, загружаемые из окружения и ``.env``.

    При ``USE_STUB_STORAGE=true`` параметры источника данных не требуются.
    В режиме ``SOURCE_MODE=google`` обязательны ``CREDENTIALS_FILE`` и
    ``GOOGLE_DRIVE_FOLDER_ID``, в режиме ``SOURCE_MODE=fixture`` — ``FIXTURE_PATH``.

    :raises pydantic.ValidationError: если настройки источника неполны.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    credentials_file: Path | None = None
    google_drive_folder_id: str | None = None
    cache_dir: Path = Path("./data")
    source_mode: Literal["google", "fixture"] = "google"
    fixture_path: Path | None = None
    use_stub_storage: bool = False
    sheets_num_retries: int = 3
    refresh_on_startup: bool = False
    log_level: str = "INFO"

    @field_validator("credentials_file", "fixture_path", mode="before")
    @classmethod
    def _blank_path_to_none(cls, value: object) -> object:
        """Превращает пустую строку из окружения в ``None``."""
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("google_drive_folder_id", mode="before")
    @classmethod
    def _blank_folder_id_to_none(cls, value: object) -> object:
        """Превращает пустой идентификатор папки в ``None``."""
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value

    @model_validator(mode="after")
    def _validate_source_settings(self) -> Self:
        """Проверяет, что для выбранного режима источника заданы все параметры."""
        if self.use_stub_storage:
            return self

        if self.source_mode == "google":
            missing = [
                name.upper()
                for name in ("credentials_file", "google_drive_folder_id")
                if getattr(self, name) is None
            ]
            if missing:
                raise ValueError(
                    "Для SOURCE_MODE=google обязательны: " + ", ".join(missing)
                )
        elif self.fixture_path is None:
            raise ValueError("Для SOURCE_MODE=fixture обязателен FIXTURE_PATH")

        return self


@lru_cache
def get_settings() -> Settings:
    """Возвращает закэшированный экземпляр настроек.

    :return: Настройки сервиса.
    :rtype: Settings
    """
    return Settings()  # pyright: ignore[reportCallIssue]
