from typing import Any

import httplib2
from google.auth.exceptions import GoogleAuthError
from googleapiclient.errors import HttpError

from app.core.exceptions import (
    SheetsAccessDeniedError,
    SheetsApiError,
    SheetsAuthorizationError,
    SheetsNetworkError,
    SheetsNotFoundError,
    SheetsRateLimitError,
)


def translate(request: Any, context: str, num_retries: int) -> Any:
    """Выполняет запрос к Google API и переводит ошибки в доменные исключения.

    :param request: Подготовленный запрос ``googleapiclient``.
    :param context: Описание операции для текста ошибки без персональных данных.
    :type context: str
    :param num_retries: Число повторов запроса на уровне клиента Google.
    :type num_retries: int
    :return: Результат выполнения запроса.
    :raises SheetsNotFoundError: если ресурс не найден (HTTP 404).
    :raises SheetsAccessDeniedError: если доступ запрещён (HTTP 401/403).
    :raises SheetsRateLimitError: если превышен лимит (HTTP 429).
    :raises SheetsApiError: при прочих ошибках HTTP.
    :raises SheetsNetworkError: при сетевых ошибках и таймаутах.
    :raises SheetsAuthorizationError: при ошибках авторизации.
    """
    try:
        return request.execute(num_retries=num_retries)
    except HttpError as e:
        status = getattr(e.resp, "status", None)
        message = f"{context}: HTTP {status}: {e.reason}"
        if status == 404:
            raise SheetsNotFoundError(message) from e
        if status in (401, 403):
            raise SheetsAccessDeniedError(message) from e
        if status == 429:
            raise SheetsRateLimitError(message) from e
        raise SheetsApiError(message) from e
    except (TimeoutError, OSError, httplib2.HttpLib2Error) as e:
        raise SheetsNetworkError(f"{context}: сетевая ошибка: {e}") from e
    except GoogleAuthError as e:
        raise SheetsAuthorizationError(f"{context}: ошибка токена: {e}") from e
