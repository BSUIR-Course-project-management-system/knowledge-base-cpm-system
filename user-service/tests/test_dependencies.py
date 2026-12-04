import asyncio
import uuid

import pytest
from fastapi.security import HTTPAuthorizationCredentials

from app.dependencies import (
    get_current_user,
    get_profile_repo,
    get_service,
    get_session,
    get_token_repo,
    get_user_repo,
)
from app.repositories import ProfileRepository, TokenRepository, UserRepository
from app.security import generate_access_token
from app.service import UserService


class FakeDBSession:
    def __init__(self) -> None:
        self.rolled_back = False
        self.closed = False

    async def rollback(self) -> None:
        self.rolled_back = True

    async def close(self) -> None:
        self.closed = True


class FakeSessionContext:
    def __init__(self, session: FakeDBSession) -> None:
        self.session = session

    async def __aenter__(self) -> FakeDBSession:
        return self.session

    async def __aexit__(self, *exc_info) -> bool:
        return False


def test_session_is_closed_after_success(monkeypatch):
    session = FakeDBSession()
    monkeypatch.setattr("app.dependencies.async_session", lambda: FakeSessionContext(session))

    async def consume() -> None:
        generator = get_session()
        assert await anext(generator) is session
        await generator.aclose()

    asyncio.run(consume())

    assert session.closed is True
    assert session.rolled_back is False


def test_session_is_rolled_back_on_error(monkeypatch):
    session = FakeDBSession()
    monkeypatch.setattr("app.dependencies.async_session", lambda: FakeSessionContext(session))

    async def consume() -> None:
        generator = get_session()
        await anext(generator)
        with pytest.raises(RuntimeError):
            await generator.athrow(RuntimeError("boom"))

    asyncio.run(consume())

    assert session.rolled_back is True
    assert session.closed is True


def test_repository_and_service_factories_use_session():
    session = FakeDBSession()

    assert isinstance(get_user_repo(session), UserRepository)
    assert isinstance(get_token_repo(session), TokenRepository)
    assert isinstance(get_profile_repo(session), ProfileRepository)

    service = get_service(session, UserRepository(session), TokenRepository(session), ProfileRepository(session))
    assert isinstance(service, UserService)
    assert service.session is session


def test_get_current_user_decodes_token():
    user_id = uuid.uuid4()
    token = generate_access_token(user_id, "admin", "family-1")

    user = get_current_user(
        HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    )

    assert user.user_id == user_id
    assert user.role == "admin"
    assert user.sid == "family-1"
