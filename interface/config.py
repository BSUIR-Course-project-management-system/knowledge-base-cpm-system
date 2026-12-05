"""Настройки клиента: адрес шлюза, таймауты и путь к сессии."""

from __future__ import annotations

import os
from pathlib import Path

DEFAULT_GATEWAY_URL = "http://localhost:8000"
DEFAULT_SESSION_PATH = Path.home() / ".cpm" / "session.json"

DEFAULT_TIMEOUT = 30.0
DOCUMENTS_TIMEOUT = 180.0
GENERATION_TIMEOUT = 300.0
NOTES_CHECK_TIMEOUT = 60.0


def _read_dotenv(path: Path) -> dict[str, str]:
    """Прочитать простой файл ``.env`` без внешних зависимостей.

    :param path: Путь к файлу.
    :return: Пары ключ-значение; пустой словарь, если файла нет.
    """
    values: dict[str, str] = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return values

    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if value and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key:
            values[key] = value
    return values


def _setting(name: str, default: str) -> str:
    """Взять настройку из окружения, затем из ``.env``, затем значение по умолчанию.

    :param name: Имя переменной.
    :param default: Значение по умолчанию.
    :return: Значение настройки.
    """
    env_value = os.getenv(name)
    if env_value:
        return env_value
    dotenv = _read_dotenv(Path.cwd() / ".env")
    return dotenv.get(name) or default


GATEWAY_URL = _setting("GATEWAY_URL", DEFAULT_GATEWAY_URL).rstrip("/")
