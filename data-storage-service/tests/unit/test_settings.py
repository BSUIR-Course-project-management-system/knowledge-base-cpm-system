from collections.abc import Iterator
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.settings import Settings, get_settings

SOURCE_ENV_VARS = (
    "CREDENTIALS_FILE",
    "GOOGLE_DRIVE_FOLDER_ID",
    "FIXTURE_PATH",
    "SOURCE_MODE",
    "USE_STUB_STORAGE",
    "CACHE_DIR",
    "LOG_LEVEL",
)


@pytest.fixture(autouse=True)
def _clear_settings_cache() -> Iterator[None]:
    """Сбрасывает кэш настроек до и после каждого теста."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Убирает переменные окружения, влияющие на настройки."""
    for name in SOURCE_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


class TestSettingsValidation:
    def test_stub_mode_does_not_require_source(
        self, clean_env: pytest.MonkeyPatch
    ) -> None:
        clean_env.setenv("USE_STUB_STORAGE", "true")

        settings = Settings(_env_file=None)

        assert settings.use_stub_storage is True
        assert settings.source_mode == "google"
        assert settings.credentials_file is None
        assert settings.google_drive_folder_id is None

    def test_google_mode_requires_credentials_and_folder(
        self, clean_env: pytest.MonkeyPatch
    ) -> None:
        clean_env.setenv("SOURCE_MODE", "google")

        with pytest.raises(ValidationError) as exc_info:
            Settings(_env_file=None)

        message = str(exc_info.value)
        assert "CREDENTIALS_FILE" in message
        assert "GOOGLE_DRIVE_FOLDER_ID" in message

    def test_google_mode_accepts_complete_configuration(
        self, clean_env: pytest.MonkeyPatch
    ) -> None:
        clean_env.setenv("SOURCE_MODE", "google")
        clean_env.setenv("CREDENTIALS_FILE", "./secrets/credentials.json")
        clean_env.setenv("GOOGLE_DRIVE_FOLDER_ID", "folder-id")

        settings = Settings(_env_file=None)

        assert settings.credentials_file == Path("secrets/credentials.json")
        assert settings.google_drive_folder_id == "folder-id"

    def test_fixture_mode_requires_path(
        self, clean_env: pytest.MonkeyPatch
    ) -> None:
        clean_env.setenv("SOURCE_MODE", "fixture")

        with pytest.raises(ValidationError, match="FIXTURE_PATH"):
            Settings(_env_file=None)

    def test_fixture_mode_accepts_path(
        self, clean_env: pytest.MonkeyPatch
    ) -> None:
        clean_env.setenv("SOURCE_MODE", "fixture")
        clean_env.setenv("FIXTURE_PATH", "tests/fixtures/raw_dump.json")

        settings = Settings(_env_file=None)

        assert settings.fixture_path == Path("tests/fixtures/raw_dump.json")

    def test_blank_values_are_treated_as_missing(
        self, clean_env: pytest.MonkeyPatch
    ) -> None:
        clean_env.setenv("USE_STUB_STORAGE", "true")
        clean_env.setenv("CREDENTIALS_FILE", "   ")
        clean_env.setenv("GOOGLE_DRIVE_FOLDER_ID", "   ")
        clean_env.setenv("FIXTURE_PATH", "")

        settings = Settings(_env_file=None)

        assert settings.credentials_file is None
        assert settings.google_drive_folder_id is None
        assert settings.fixture_path is None

    def test_defaults(self, clean_env: pytest.MonkeyPatch) -> None:
        clean_env.setenv("USE_STUB_STORAGE", "true")

        settings = Settings(_env_file=None)

        assert settings.cache_dir == Path("data")
        assert settings.sheets_num_retries == 3
        assert settings.refresh_on_startup is False
        assert settings.log_level == "INFO"


class TestGetSettings:
    def test_result_is_cached(self, clean_env: pytest.MonkeyPatch) -> None:
        clean_env.setenv("USE_STUB_STORAGE", "true")

        assert get_settings() is get_settings()

    def test_cache_clear_rereads_environment(
        self, clean_env: pytest.MonkeyPatch
    ) -> None:
        clean_env.setenv("USE_STUB_STORAGE", "true")
        clean_env.setenv("LOG_LEVEL", "INFO")
        assert get_settings().log_level == "INFO"

        clean_env.setenv("LOG_LEVEL", "DEBUG")
        get_settings.cache_clear()

        assert get_settings().log_level == "DEBUG"
