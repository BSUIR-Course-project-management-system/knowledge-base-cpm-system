import asyncio

import httpx
import pytest
from fastapi import HTTPException

from app.api_client import request_service


class FakeResponse:
    def __init__(
        self,
        payload=None,
        status_code: int = 200,
        text: str = "",
        json_error: bool = False,
    ) -> None:
        self.payload = payload
        self.status_code = status_code
        self.text = text
        self.reason_phrase = "Upstream error"
        self.json_error = json_error

    def json(self):
        if self.json_error:
            raise ValueError("not a json response")
        return self.payload


class FakeAsyncClient:
    response: FakeResponse = FakeResponse({})
    error: Exception | None = None
    calls: list[dict] = []

    def __init__(self, *args, **kwargs) -> None:
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args) -> bool:
        return False

    async def request(self, **kwargs):
        FakeAsyncClient.calls.append(kwargs)
        if FakeAsyncClient.error is not None:
            raise FakeAsyncClient.error
        return FakeAsyncClient.response


@pytest.fixture
def fake_client(monkeypatch):
    FakeAsyncClient.calls = []
    FakeAsyncClient.error = None
    FakeAsyncClient.response = FakeResponse({})
    monkeypatch.setattr("app.api_client.httpx.AsyncClient", FakeAsyncClient)
    return FakeAsyncClient


def test_sends_json_body_and_returns_payload(fake_client):
    fake_client.response = FakeResponse({"ok": True})

    result = asyncio.run(
        request_service(
            "POST",
            "http://upstream/api",
            body={"name": "test"},
            params={"limit": 5},
        )
    )

    assert result == {"ok": True}
    call = fake_client.calls[0]
    assert call["method"] == "POST"
    assert call["url"] == "http://upstream/api"
    assert call["json"] == {"name": "test"}
    assert call["params"] == {"limit": 5}
    assert call["timeout"] == 30


def test_files_request_uses_multipart_and_longer_timeout(fake_client):
    files = [("files", ("note.pdf", b"content", "application/pdf"))]

    asyncio.run(request_service("POST", "http://upstream/check", files=files))

    call = fake_client.calls[0]
    assert call["files"] == files
    assert "json" not in call
    assert call["timeout"] == 60


def test_custom_timeout_is_forwarded(fake_client):
    asyncio.run(
        request_service("POST", "http://upstream/search", body={}, timeout=180)
    )

    assert fake_client.calls[0]["timeout"] == 180


def test_return_response_returns_response_object(fake_client):
    response = FakeResponse({"ok": True})
    fake_client.response = response

    result = asyncio.run(
        request_service("GET", "http://upstream/file", return_response=True)
    )

    assert result is response


def test_upstream_json_error_is_propagated(fake_client):
    fake_client.response = FakeResponse(
        {"detail": "not found"}, status_code=404
    )

    with pytest.raises(HTTPException) as error:
        asyncio.run(request_service("GET", "http://upstream/missing"))

    assert error.value.status_code == 404
    assert error.value.detail == {"detail": "not found"}


def test_upstream_non_json_error_uses_text(fake_client):
    fake_client.response = FakeResponse(
        status_code=502, text="bad gateway", json_error=True
    )

    with pytest.raises(HTTPException) as error:
        asyncio.run(request_service("GET", "http://upstream/broken"))

    assert error.value.status_code == 502
    assert error.value.detail == "bad gateway"


def test_connection_error_becomes_503(fake_client):
    request = httpx.Request("GET", "http://upstream/down")
    fake_client.error = httpx.ConnectError("connection refused", request=request)

    with pytest.raises(HTTPException) as error:
        asyncio.run(request_service("GET", "http://upstream/down"))

    assert error.value.status_code == 503
    assert str(request.url) in error.value.detail
