"""Ошибки клиента шлюза."""

from __future__ import annotations

from typing import Any


class ApiError(Exception):
    """Ошибка запроса к api-gateway.

    :param status_code: HTTP-код ответа.
    :param message: Понятное пользователю сообщение.
    :param detail: Исходное описание ошибки от сервиса.
    """

    def __init__(
        self,
        status_code: int,
        message: str,
        detail: Any | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.detail = detail

    def __str__(self) -> str:
        """Вернуть текст ошибки для вывода."""
        return self.message


class AuthError(ApiError):
    """Требуется повторный вход: токен отсутствует, истёк или отозван."""

    def __init__(self, message: str = "Требуется вход в систему.", detail: Any = None):
        super().__init__(401, message, detail)


class ServiceUnavailable(ApiError):
    """Сервис недоступен или не ответил за отведённое время."""

    def __init__(
        self,
        message: str = "Сервис временно недоступен. Попробуйте позже.",
        detail: Any = None,
    ):
        super().__init__(503, message, detail)
