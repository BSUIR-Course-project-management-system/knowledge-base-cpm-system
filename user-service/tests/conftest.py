import os
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ["DB_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ.setdefault("JWT_SECRET", "test-secret")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("ACCESS_TTL", "15")
os.environ.setdefault("REFRESH_TTl", "30")

import pytest
from fastapi.testclient import TestClient

from app.dependencies import get_service
from app.main import app
from app.models import RefreshToken, StudentProfile, TeacherProfile, User
from app.service import UserService


class FakeSession:
    def __init__(self) -> None:
        self.commits = 0
        self.rolled_back = False

    async def commit(self) -> None:
        self.commits += 1

    async def flush(self, objects=None) -> None:
        return None

    async def rollback(self) -> None:
        self.rolled_back = True

    async def close(self) -> None:
        return None


class FakeStorage:
    def __init__(self) -> None:
        self.users: dict[uuid.UUID, User] = {}
        self.tokens: dict[str, RefreshToken] = {}
        self.student_profiles: dict[uuid.UUID, StudentProfile] = {}
        self.teacher_profiles: dict[uuid.UUID, TeacherProfile] = {}


class FakeUserRepository:
    def __init__(self, storage: FakeStorage) -> None:
        self.storage = storage

    async def get_by_id(self, id: uuid.UUID) -> User | None:
        return self.storage.users.get(id)

    async def get_by_login(self, login: str) -> User | None:
        login = login.strip()
        for user in self.storage.users.values():
            if "@" in login:
                if user.email == login and user.role in ("teacher", "admin"):
                    return user
            elif user.student_number == login and user.role == "student":
                return user
        return None

    async def email_exists(self, email: str) -> bool:
        return any(user.email == email for user in self.storage.users.values())

    async def student_number_exists(self, student_number: str) -> bool:
        return any(
            user.student_number == student_number
            for user in self.storage.users.values()
        )

    async def get_by_student_number(self, student_number: str) -> User | None:
        for user in self.storage.users.values():
            if user.student_number == student_number:
                return user
        return None

    async def get_by_email(self, email: str) -> User | None:
        for user in self.storage.users.values():
            if user.email == email:
                return user
        return None

    async def list(self, limit: int = 10, offset: int = 0) -> list[User]:
        return list(self.storage.users.values())[offset : offset + limit]

    async def create(self, **kwargs) -> User:
        user = User(
            id=uuid.uuid4(),
            email=kwargs["email"],
            student_number=kwargs["student_number"],
            password_hash=kwargs["password_hash"],
            role=kwargs["role"],
        )
        self.storage.users[user.id] = user
        return user

    async def update(self, id: uuid.UUID, **kwargs) -> User | None:
        user = self.storage.users.get(id)
        if user is None:
            return None
        for field, value in kwargs.items():
            setattr(user, field, value)
        return user

    async def delete(self, id: uuid.UUID) -> None:
        self.storage.users.pop(id, None)


class FakeTokenRepository:
    def __init__(self, storage: FakeStorage) -> None:
        self.storage = storage

    async def get_by_jti(self, jti: str) -> RefreshToken | None:
        return self.storage.tokens.get(jti)

    async def get_by_family_id(self, family_id: str) -> list[RefreshToken]:
        return [
            token
            for token in self.storage.tokens.values()
            if token.family_id == family_id
        ]

    async def get_by_user_id(self, user_id: uuid.UUID) -> list[RefreshToken]:
        return [
            token
            for token in self.storage.tokens.values()
            if token.user_id == user_id
        ]

    async def create(self, data) -> RefreshToken:
        token = RefreshToken(
            id=uuid.uuid4(),
            jti=data.jti,
            user_id=data.user_id,
            family_id=data.family_id,
            expires_at=data.expires_at,
            revoked=False,
            replaced_by_jti=data.replaced_by_jti,
        )
        self.storage.tokens[token.jti] = token
        return token

    async def revoke(self, jti: str, replaced_by_jti: str | None = None) -> int:
        token = self.storage.tokens.get(jti)
        if token is None or token.revoked:
            return 0
        token.revoked = True
        token.replaced_by_jti = replaced_by_jti
        return 1

    async def revoke_family(self, family_id: str) -> int:
        count = 0
        for token in self.storage.tokens.values():
            if token.family_id == family_id and not token.revoked:
                token.revoked = True
                count += 1
        return count

    async def revoke_all_for_user(self, user_id: uuid.UUID) -> int:
        count = 0
        for token in self.storage.tokens.values():
            if token.user_id == user_id and not token.revoked:
                token.revoked = True
                count += 1
        return count


class FakeProfileRepository:
    def __init__(self, storage: FakeStorage) -> None:
        self.storage = storage

    async def get_student_profile(self, user_id: uuid.UUID) -> StudentProfile | None:
        return self.storage.student_profiles.get(user_id)

    async def get_teacher_profile(self, user_id: uuid.UUID) -> TeacherProfile | None:
        return self.storage.teacher_profiles.get(user_id)

    async def create_student_profile(
        self, user_id: uuid.UUID, **fields
    ) -> StudentProfile:
        profile = StudentProfile(
            id=uuid.uuid4(),
            user_id=user_id,
            technologies=[],
            **fields,
        )
        self.storage.student_profiles[user_id] = profile
        return profile

    async def create_teacher_profile(
        self, user_id: uuid.UUID, **fields
    ) -> TeacherProfile:
        profile = TeacherProfile(id=uuid.uuid4(), user_id=user_id, **fields)
        self.storage.teacher_profiles[user_id] = profile
        return profile

    async def update_student_profile(
        self, user_id: uuid.UUID, **fields
    ) -> StudentProfile | None:
        profile = self.storage.student_profiles.get(user_id)
        if profile is None:
            return None
        for field, value in fields.items():
            setattr(profile, field, value)
        return profile

    async def update_teacher_profile(
        self, user_id: uuid.UUID, **fields
    ) -> TeacherProfile | None:
        profile = self.storage.teacher_profiles.get(user_id)
        if profile is None:
            return None
        for field, value in fields.items():
            setattr(profile, field, value)
        return profile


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


def teacher_payload(**overrides) -> dict:
    data = {
        "first_name": "Мария",
        "surname": "Петрова",
        "middle_name": "Ивановна",
        "email": "teacher@example.com",
        "password": "Secret123!",
        "password_confirm": "Secret123!",
        "role": "teacher",
    }
    data.update(overrides)
    return data


def login_payload(login: str, password: str) -> dict:
    return {"login": login, "password": password}


def auth_header(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


@pytest.fixture
def storage() -> FakeStorage:
    return FakeStorage()


@pytest.fixture
def service(storage: FakeStorage) -> UserService:
    return UserService(
        FakeUserRepository(storage),
        FakeTokenRepository(storage),
        FakeProfileRepository(storage),
        FakeSession(),
    )


@pytest.fixture
def client(service: UserService) -> TestClient:
    app.dependency_overrides[get_service] = lambda: service
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
