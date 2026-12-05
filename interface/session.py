"""Хранение токенов в ``~/.cpm/session.json``."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from interface.config import DEFAULT_SESSION_PATH


class Session:
    """Сессия пользователя: токены доступа и обновления.

    :param path: Путь к файлу сессии; по умолчанию ``~/.cpm/session.json``.
    """

    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path is not None else DEFAULT_SESSION_PATH
        self._access_token: str | None = None
        self._refresh_token: str | None = None
        self.load()

    @property
    def access_token(self) -> str | None:
        """Access-токен."""
        return self._access_token

    @property
    def refresh_token(self) -> str | None:
        """Refresh-токен."""
        return self._refresh_token

    @property
    def tokens(self) -> dict[str, str]:
        """Словарь с токенами для запросов и сохранения."""
        tokens: dict[str, str] = {}
        if self._access_token:
            tokens["access_token"] = self._access_token
        if self._refresh_token:
            tokens["refresh_token"] = self._refresh_token
        return tokens

    def load(self) -> bool:
        """Загрузить токены из файла.

        :return: ``True``, если файл содержит корректные токены.
        """
        try:
            data: Any = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False

        if not isinstance(data, dict):
            return False

        access = data.get("access_token")
        refresh = data.get("refresh_token")
        if not isinstance(access, str) or not isinstance(refresh, str):
            return False

        self._access_token = access
        self._refresh_token = refresh
        return True

    def save(self, tokens: dict[str, str]) -> None:
        """Сохранить токены и выставить права ``600``.

        :param tokens: Словарь с ``access_token`` и ``refresh_token``.
        """
        access = tokens.get("access_token")
        refresh = tokens.get("refresh_token")
        if not access or not refresh:
            raise ValueError("В сессии должны быть access_token и refresh_token")

        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            os.chmod(self.path.parent, 0o700)
        except OSError:
            pass

        temporary = self.path.with_name(self.path.name + ".tmp")
        temporary.write_text(
            json.dumps(
                {"access_token": access, "refresh_token": refresh},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        try:
            os.chmod(temporary, 0o600)
        except OSError:
            pass
        os.replace(temporary, self.path)

        self._access_token = access
        self._refresh_token = refresh

    def clear(self) -> None:
        """Удалить токены из памяти и файла."""
        self._access_token = None
        self._refresh_token = None
        try:
            self.path.unlink()
        except OSError:
            pass
