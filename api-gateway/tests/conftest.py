import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ.setdefault("JWT_SECRET", "test-secret")
os.environ.setdefault("JWT_ALGORITHM", "HS256")

import jwt
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app


def make_token(
    role: str = "student",
    user_id: uuid.UUID | None = None,
    family_id: str = "test-session",
    secret: str | None = None,
    expired: bool = False,
) -> str:
    expires_at = datetime.now(timezone.utc) + (
        timedelta(minutes=-1) if expired else timedelta(minutes=15)
    )
    payload = {
        "sub": str(user_id or uuid.uuid4()),
        "role": role,
        "sid": family_id,
        "exp": expires_at,
    }
    return jwt.encode(
        payload,
        secret or settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )


def auth_headers(role: str = "student", **kwargs) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(role, **kwargs)}"}


def student_payload(**overrides) -> dict:
    data = {
        "first_name": "Иван",
        "surname": "Кулик",
        "middle_name": "Сергеевич",
        "group": "421702",
        "student_number": "42170201",
        "email": "student@example.com",
        "password": "Secret123!",
        "password_confirm": "Secret123!",
        "role": "student",
    }
    data.update(overrides)
    return data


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


@pytest.fixture
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client
