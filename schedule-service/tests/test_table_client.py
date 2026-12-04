import asyncio

import httpx
import pytest
from fastapi import HTTPException

from app.clients.table import TableClient
from app.config import settings
from app.dependencies import get_service, get_table_client


class FakeResponse:
    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def json(self) -> dict:
        return self.payload


class FakeAsyncClient:
    response: FakeResponse | None = None
    error: Exception | None = None
    calls: list[dict] = []

    def __init__(self, *args, **kwargs) -> None:
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args) -> bool:
        return False

    async def get(self, url, **kwargs):
        FakeAsyncClient.calls.append({"url": url, **kwargs})
        if FakeAsyncClient.error is not None:
            raise FakeAsyncClient.error
        return FakeAsyncClient.response


class TestTableClient:
    def test_returns_milestones_payload(self, monkeypatch):
        FakeAsyncClient.calls = []
        FakeAsyncClient.error = None
        FakeAsyncClient.response = FakeResponse({"milestone_1": []})
        monkeypatch.setattr("app.clients.table.httpx.AsyncClient", FakeAsyncClient)

        milestones = asyncio.run(TableClient().get_milestones("Петров П.П.", 2027))

        assert milestones == {"milestone_1": []}
        url = FakeAsyncClient.calls[0]["url"]
        assert url.startswith(f"{settings.DATA_STORAGE_URL}/milestones?")

    def test_connection_error_becomes_503(self, monkeypatch):
        request = httpx.Request("GET", "http://data-storage/milestones")
        FakeAsyncClient.calls = []
        FakeAsyncClient.error = httpx.ConnectError("refused", request=request)
        monkeypatch.setattr("app.clients.table.httpx.AsyncClient", FakeAsyncClient)

        with pytest.raises(HTTPException) as error:
            asyncio.run(TableClient().get_milestones("Петров П.П.", 2027))

        assert error.value.status_code == 503
        assert str(request.url) in error.value.detail


def test_dependencies_build_client_and_service():
    client = get_table_client()
    service = get_service(client)

    assert isinstance(client, TableClient)
    assert service.table_client is client
