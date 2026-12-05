"""HTTP-клиент api-gateway: токены, refresh и преобразование ошибок."""

from __future__ import annotations

import base64
import binascii
import json
from typing import Any

import httpx

from interface.config import DEFAULT_TIMEOUT, GATEWAY_URL
from interface.endpoints import EndpointsMixin
from interface.errors import ApiError, AuthError, ServiceUnavailable
from interface.session import Session

API_PREFIX = "/api"

_TRANSLATIONS = {
    "Invalid credentials.": "Неверный логин или пароль.",
    "Token expired": "Срок действия сессии истёк.",
    "Invalid token": "Некорректный токен.",
    "Unknown token.": "Сессия не найдена. Войдите снова.",
    "Token reuse detection.": "Сессия отозвана. Войдите снова.",
    "Passwords must match.": "Пароли не совпадают.",
    "User with this email already exists.": "Пользователь с таким email уже существует.",
    "User with this student number already exists.": (
        "Пользователь с таким номером зачётки уже существует."
    ),
    "You dont have permissions for this action": (
        "Недостаточно прав для этого действия."
    ),
}

_LOCATIONS = {"body", "query", "path", "header", "cookie"}


def decode_token_payload(token: str) -> dict[str, Any]:
    """Прочитать payload JWT без проверки подписи.

    :param token: JWT-токен.
    :return: Payload токена либо пустой словарь при ошибке.
    """
    try:
        encoded = token.split(".")[1]
        encoded += "=" * (-len(encoded) % 4)
        payload = json.loads(base64.urlsafe_b64decode(encoded))
    except (IndexError, ValueError, TypeError, binascii.Error):
        return {}
    return payload if isinstance(payload, dict) else {}


def _translate(message: str) -> str:
    """Перевести известные сообщения сервисов на русский.

    :param message: Исходный текст.
    :return: Переведённый или исходный текст.
    """
    return _TRANSLATIONS.get(message.strip(), message.strip())


def _format_validation_item(item: Any) -> str:
    """Собрать читаемое описание одного элемента ошибки 422.

    :param item: Элемент списка ошибок FastAPI.
    :return: Текст ошибки.
    """
    if not isinstance(item, dict):
        return str(item)

    message = item.get("msg") or item.get("message") or item.get("error")
    location = item.get("loc") or []
    if isinstance(location, (list, tuple)):
        field = ".".join(str(part) for part in location if str(part) not in _LOCATIONS)
    else:
        field = str(location)

    if field and message:
        return f"{field}: {message}"
    if message:
        return str(message)
    return json.dumps(item, ensure_ascii=False)


def _format_detail(detail: Any) -> str:
    """Превратить ``detail`` ответа шлюза в понятный текст.

    :param detail: Значение поля ``detail``.
    :return: Текст ошибки.
    """
    if detail is None:
        return ""
    if isinstance(detail, str):
        return _translate(detail)
    if isinstance(detail, list):
        parts = [_format_validation_item(item) for item in detail]
        return "; ".join(part for part in parts if part)
    if isinstance(detail, dict):
        if "errors" in detail:
            return _format_detail(detail["errors"])
        if "detail" in detail:
            return _format_detail(detail["detail"])
        if "msg" in detail or "message" in detail:
            return _format_validation_item(detail)
        return json.dumps(detail, ensure_ascii=False)
    return str(detail)


def _error_from_response(response: httpx.Response) -> ApiError:
    """Построить исключение по ответу шлюза.

    :param response: Ответ с HTTP-кодом ошибки.
    :return: Исключение с понятным сообщением.
    """
    try:
        payload = response.json()
    except ValueError:
        payload = response.text

    if isinstance(payload, dict) and "detail" in payload:
        detail = payload["detail"]
    else:
        detail = payload

    message = _format_detail(detail)
    status = response.status_code

    if status == 401:
        return AuthError(message or "Требуется вход в систему.", detail)
    if status == 403:
        return ApiError(
            403,
            message or "Недостаточно прав для этого действия.",
            detail,
        )
    if status == 422:
        return ApiError(
            422,
            f"Неверные данные. {message}" if message else "Неверные данные запроса.",
            detail,
        )
    if status == 503:
        return ServiceUnavailable(
            "Сервис временно недоступен. Попробуйте позже.",
            detail,
        )
    return ApiError(
        status,
        message or f"Ошибка сервиса (код {status}).",
        detail,
    )


class GatewayClient(EndpointsMixin):
    """Клиент api-gateway.

    :param base_url: Базовый адрес шлюза.
    :param session: Хранилище токенов.
    :param http_client: Готовый ``httpx.Client`` (для тестов).
    :param timeout: Таймаут обычных запросов в секундах.
    """

    def __init__(
        self,
        base_url: str = GATEWAY_URL,
        session: Session | None = None,
        http_client: httpx.Client | None = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.session = session
        self.timeout = timeout
        self._client = http_client or httpx.Client(timeout=timeout)
        self._access_token: str | None = None
        self._refresh_token: str | None = None

        if session is not None:
            self._access_token = session.access_token
            self._refresh_token = session.refresh_token

    @property
    def access_token(self) -> str | None:
        """Текущий access-токен."""
        return self._access_token

    @property
    def refresh_token(self) -> str | None:
        """Текущий refresh-токен."""
        return self._refresh_token

    @property
    def is_authenticated(self) -> bool:
        """Есть ли access-токен."""
        return bool(self._access_token)

    @property
    def token_payload(self) -> dict[str, Any]:
        """Payload текущего access-токена."""
        if not self._access_token:
            return {}
        return decode_token_payload(self._access_token)

    @property
    def role(self) -> str | None:
        """Роль из access-токена."""
        role = self.token_payload.get("role")
        return role if isinstance(role, str) else None

    @property
    def user_id(self) -> str | None:
        """Идентификатор пользователя из access-токена."""
        user_id = self.token_payload.get("sub")
        return user_id if isinstance(user_id, str) else None

    def close(self) -> None:
        """Закрыть HTTP-клиент."""
        self._client.close()

    def __enter__(self) -> "GatewayClient":
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def _url(self, path: str) -> str:
        """Собрать полный адрес эндпоинта.

        :param path: Путь после ``/api``.
        :return: Полный URL.
        """
        if self.base_url.endswith(API_PREFIX):
            return f"{self.base_url}{path}"
        return f"{self.base_url}{API_PREFIX}{path}"

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: Any | None = None,
        params: dict[str, Any] | None = None,
        files: Any | None = None,
        timeout: float | None = None,
        auth: bool = True,
        allow_refresh: bool = True,
    ) -> httpx.Response:
        """Выполнить запрос к шлюзу.

        :param method: HTTP-метод.
        :param path: Путь после ``/api``.
        :param json_body: Тело запроса в JSON.
        :param params: Query-параметры.
        :param files: Файлы для multipart-запроса.
        :param timeout: Таймаут запроса; по умолчанию общий таймаут клиента.
        :param auth: Добавлять ли заголовок Authorization.
        :param allow_refresh: Разрешить ли обновление токена при 401.
        :return: Успешный ответ.
        :raises AuthError: При 401 или неудачном refresh.
        :raises ServiceUnavailable: Если шлюз недоступен.
        :raises ApiError: При остальных ошибках.
        """
        headers = {"Accept": "application/json"}
        if auth and self._access_token:
            headers["Authorization"] = f"Bearer {self._access_token}"

        request_kwargs: dict[str, Any] = {
            "headers": headers,
            "params": params,
            "timeout": timeout or self.timeout,
        }
        if files is not None:
            request_kwargs["files"] = files
        elif json_body is not None:
            request_kwargs["json"] = json_body

        try:
            response = self._client.request(
                method,
                self._url(path),
                **request_kwargs,
            )
        except httpx.TimeoutException as exc:
            raise ServiceUnavailable(
                "Превышено время ожидания ответа сервиса.", str(exc)
            ) from exc
        except httpx.RequestError as exc:
            raise ServiceUnavailable(
                "Не удалось подключиться к api-gateway.", str(exc)
            ) from exc

        if response.status_code == 401:
            if allow_refresh and self._refresh_token:
                self.refresh()
                return self._request(
                    method,
                    path,
                    json_body=json_body,
                    params=params,
                    files=files,
                    timeout=timeout,
                    auth=auth,
                    allow_refresh=False,
                )
            if auth:
                self.clear_auth()
            raise _error_from_response(response)

        if response.status_code >= 400:
            raise _error_from_response(response)

        return response

    def _request_json(
        self,
        method: str,
        path: str,
        **kwargs: Any,
    ) -> Any:
        """Выполнить запрос и вернуть JSON-ответ.

        :param method: HTTP-метод.
        :param path: Путь после ``/api``.
        :param kwargs: Аргументы :meth:`_request`.
        :return: Разобранный JSON либо ``None`` для пустого ответа.
        """
        response = self._request(method, path, **kwargs)
        if not response.content:
            return None
        try:
            return response.json()
        except ValueError:
            return None

    def _set_tokens(self, data: Any) -> None:
        """Сохранить токены из ответа сервиса.

        :param data: Ответ с ``access_token`` и ``refresh_token``.
        """
        if not isinstance(data, dict):
            raise AuthError("Сервис вернул некорректный ответ с токенами.")
        access = data.get("access_token")
        refresh = data.get("refresh_token")
        if not isinstance(access, str) or not isinstance(refresh, str):
            raise AuthError("Сервис вернул неполные токены.")

        self._access_token = access
        self._refresh_token = refresh
        if self.session is not None:
            self.session.save({"access_token": access, "refresh_token": refresh})

    def clear_auth(self) -> None:
        """Удалить токены из памяти и хранилища."""
        self._access_token = None
        self._refresh_token = None
        if self.session is not None:
            self.session.clear()
