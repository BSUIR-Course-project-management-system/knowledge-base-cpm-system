from typing import Any

import httplib2
import pytest
from google.auth.exceptions import GoogleAuthError
from googleapiclient.errors import HttpError

from app.adapters.google.errors import translate
from app.core.exceptions import (
    SheetsAccessDeniedError,
    SheetsApiError,
    SheetsAuthorizationError,
    SheetsNetworkError,
    SheetsNotFoundError,
    SheetsRateLimitError,
)


class FakeRequest:
    """Запрос с заранее заданным результатом или ошибкой."""

    def __init__(self, result: Any = None, error: Exception | None = None) -> None:
        self._result = result
        self._error = error
        self.num_retries: int | None = None

    def execute(self, num_retries: int) -> Any:
        self.num_retries = num_retries
        if self._error is not None:
            raise self._error
        return self._result


def _http_error(status: int) -> HttpError:
    response = httplib2.Response({"status": status, "reason": "test reason"})
    return HttpError(response, b'{"error": {"message": "boom"}}')


class TestTranslate:
    def test_returns_result_and_passes_retries(self) -> None:
        request = FakeRequest(result={"ok": True})

        result = translate(request, "контекст", num_retries=4)

        assert result == {"ok": True}
        assert request.num_retries == 4

    @pytest.mark.parametrize(
        ("status", "expected_error"),
        [
            (404, SheetsNotFoundError),
            (401, SheetsAccessDeniedError),
            (403, SheetsAccessDeniedError),
            (429, SheetsRateLimitError),
            (500, SheetsApiError),
            (400, SheetsApiError),
        ],
    )
    def test_translates_http_errors(
        self,
        status: int,
        expected_error: type[Exception],
    ) -> None:
        request = FakeRequest(error=_http_error(status))

        with pytest.raises(expected_error) as exc_info:
            translate(request, "контекст", num_retries=0)

        assert exc_info.value.__cause__ is request._error
        assert "контекст" in str(exc_info.value)

    @pytest.mark.parametrize(
        "error",
        [
            TimeoutError("timeout"),
            OSError("network"),
            httplib2.HttpLib2Error("http lib"),
        ],
    )
    def test_translates_network_errors(self, error: Exception) -> None:
        request = FakeRequest(error=error)

        with pytest.raises(SheetsNetworkError) as exc_info:
            translate(request, "контекст", num_retries=1)

        assert exc_info.value.__cause__ is error

    def test_translates_authorization_error(self) -> None:
        error = GoogleAuthError("bad token")
        request = FakeRequest(error=error)

        with pytest.raises(SheetsAuthorizationError) as exc_info:
            translate(request, "контекст", num_retries=1)

        assert exc_info.value.__cause__ is error
