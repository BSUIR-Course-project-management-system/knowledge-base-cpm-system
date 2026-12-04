import sys
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.clients import TableClient
from app.dependencies import get_service
from app.main import app
from app.schemas import ScheduleGenerateSchema
from app.service import Service


def schedule_payload(**overrides) -> dict:
    data = {
        "examiner": "Петров П.П.",
        "year": 2027,
        "start_date": "2027-03-01T15:00:00",
        "end_date": "2027-03-31T19:00:00",
        "duration_minutes": 30,
    }
    data.update(overrides)
    return data


def schedule_schema(**overrides) -> ScheduleGenerateSchema:
    return ScheduleGenerateSchema(**schedule_payload(**overrides))


@pytest.fixture
def table_client() -> AsyncMock:
    return AsyncMock(spec=TableClient)


@pytest.fixture
def service(table_client: AsyncMock) -> Service:
    return Service(table_client)


@pytest.fixture
def client(table_client: AsyncMock) -> TestClient:
    app.dependency_overrides[get_service] = lambda: Service(table_client)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
