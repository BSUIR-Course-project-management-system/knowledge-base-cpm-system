import asyncio
import uuid
from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from app.models import User
from app.schemas import (
    LoginSchema,
    RequestRefreshSchema,
    StudentRegistrationSchema,
    TokenCreateSchema,
    TeacherRegistrationSchema,
)
from app.security import generate_refresh_token
from tests.conftest import student_payload, teacher_payload


def run(coro):
    return asyncio.run(coro)


def register_student(service, **overrides):
    return run(service.register(StudentRegistrationSchema(**student_payload(**overrides))))


def register_teacher(service, **overrides):
    return run(service.register(TeacherRegistrationSchema(**teacher_payload(**overrides))))


class TestRegistrationErrors:
    def test_password_mismatch_is_rejected(self, service):
        schema = StudentRegistrationSchema(
            **student_payload(password_confirm="different")
        )

        with pytest.raises(HTTPException) as error:
            run(service.register(schema))

        assert error.value.status_code == 400
        assert error.value.detail == "Passwords must match."

    def test_duplicate_student_number_is_rejected(self, service):
        register_student(service)

        with pytest.raises(HTTPException) as error:
            register_student(
                service,
                email="second@example.com",
                password_confirm="Secret123!",
            )

        assert error.value.status_code == 409
        assert error.value.detail == "User with this student number already exists."


class TestRefreshErrors:
    def test_unknown_refresh_token_is_rejected(self, service):
        token, _, _ = generate_refresh_token(uuid.uuid4(), "family-1")

        with pytest.raises(HTTPException) as error:
            run(service.refresh(RequestRefreshSchema(refresh_token=token)))

        assert error.value.status_code == 401
        assert error.value.detail == "Unknown token."

    def test_refresh_for_missing_user_is_rejected(self, service):
        user_id = uuid.uuid4()
        token, jti, expires_at = generate_refresh_token(user_id, "family-1")
        run(
            service.token_repo.create(
                TokenCreateSchema(
                    jti=jti,
                    user_id=user_id,
                    family_id="family-1",
                    expires_at=expires_at,
                )
            )
        )

        with pytest.raises(HTTPException) as error:
            run(service.refresh(RequestRefreshSchema(refresh_token=token)))

        assert error.value.status_code == 401
        assert error.value.detail == "Invalid token."


class TestAdminOperations:
    def test_list_and_get_user(self, service, storage):
        register_student(service)
        user = next(iter(storage.users.values()))

        assert run(service.list_users()) == [user]
        assert run(service.get_user(user.id)) is user

    def test_get_missing_user_returns_404(self, service):
        with pytest.raises(HTTPException) as error:
            run(service.get_user(uuid.uuid4()))

        assert error.value.status_code == 404

    def test_update_email_and_student_number(self, service, storage):
        register_student(service)
        user = next(iter(storage.users.values()))

        updated = run(
            service.update_user(
                user.id, email="new@example.com", student_number="42170299"
            )
        )

        assert updated.email == "new@example.com"
        assert updated.student_number == "42170299"

    def test_unchanged_email_and_number_skip_conflict_checks(self, service, storage):
        register_student(service)
        user = next(iter(storage.users.values()))

        updated = run(
            service.update_user(
                user.id, email=user.email, student_number=user.student_number
            )
        )

        assert updated is user

    def test_update_to_taken_email_returns_409(self, service, storage):
        register_student(service)
        register_student(
            service, email="second@example.com", student_number="42170202"
        )
        first = next(user for user in storage.users.values() if user.email == "student@example.com")

        with pytest.raises(HTTPException) as error:
            run(service.update_user(first.id, email="second@example.com"))

        assert error.value.status_code == 409
        assert error.value.detail == "User with this email already exists."

    def test_update_to_taken_student_number_returns_409(self, service, storage):
        register_student(service)
        register_student(
            service, email="second@example.com", student_number="42170202"
        )
        first = next(user for user in storage.users.values() if user.email == "student@example.com")

        with pytest.raises(HTTPException) as error:
            run(service.update_user(first.id, student_number="42170202"))

        assert error.value.status_code == 409
        assert error.value.detail == "User with this student number already exists."

    def test_update_missing_user_returns_404(self, service):
        with pytest.raises(HTTPException) as error:
            run(service.update_user(uuid.uuid4(), email="new@example.com"))

        assert error.value.status_code == 404

    def test_update_returns_404_when_repository_lost_user(self, service, storage, monkeypatch):
        register_student(service)
        user = next(iter(storage.users.values()))

        async def missing_update(user_id, **fields):
            return None

        monkeypatch.setattr(service.user_repo, "update", missing_update)

        with pytest.raises(HTTPException) as error:
            run(service.update_user(user.id, email="new@example.com"))

        assert error.value.status_code == 404

    def test_delete_user(self, service, storage):
        register_student(service)
        user = next(iter(storage.users.values()))

        run(service.delete_user(user.id))

        assert storage.users == {}

    def test_delete_missing_user_returns_404(self, service):
        with pytest.raises(HTTPException) as error:
            run(service.delete_user(uuid.uuid4()))

        assert error.value.status_code == 404


class TestSessionRevocation:
    def test_revoke_by_family_returns_count(self, service, storage):
        register_student(service)
        family_id = next(iter(storage.tokens.values())).family_id

        assert run(service.revoke_by_family(family_id)) == 1
        assert all(token.revoked for token in storage.tokens.values())

    def test_revoke_user_sessions_returns_count(self, service, storage):
        register_student(service)
        user = next(iter(storage.users.values()))
        run(service.login(LoginSchema(login="42170201", password="Secret123!")))

        assert run(service.revoke_user_sessions(user.id)) == 2

    def test_revoke_sessions_for_missing_user_returns_404(self, service):
        with pytest.raises(HTTPException) as error:
            run(service.revoke_user_sessions(uuid.uuid4()))

        assert error.value.status_code == 404


class TestProfileUpdates:
    def test_student_updates_name(self, service, storage):
        register_student(service)
        user = next(iter(storage.users.values()))

        profile = run(service.update_profile(user.id, first_name="Пётр"))

        assert profile.first_name == "Пётр"
        assert profile.group == "421702"

    def test_student_changes_email(self, service, storage):
        register_student(service)
        user = next(iter(storage.users.values()))

        run(service.update_profile(user.id, email="new@example.com"))

        assert user.email == "new@example.com"

    def test_student_cannot_take_another_email(self, service, storage):
        register_student(service)
        register_student(
            service, email="second@example.com", student_number="42170202"
        )
        first = next(user for user in storage.users.values() if user.email == "student@example.com")

        with pytest.raises(HTTPException) as error:
            run(service.update_profile(first.id, email="second@example.com"))

        assert error.value.status_code == 409

    def test_teacher_cannot_set_group(self, service, storage):
        register_teacher(service)
        teacher = next(iter(storage.users.values()))

        with pytest.raises(HTTPException) as error:
            run(service.update_profile(teacher.id, group="421702"))

        assert error.value.status_code == 400
        assert error.value.detail == "Teacher cannot have group or technologies."

    def test_admin_cannot_have_profile(self, service, storage):
        admin = User(
            id=uuid.uuid4(),
            email="admin@example.com",
            student_number=None,
            password_hash="hash",
            role="admin",
        )
        storage.users[admin.id] = admin

        with pytest.raises(HTTPException) as error:
            run(service.update_profile(admin.id, first_name="Админ"))

        assert error.value.status_code == 400
        assert error.value.detail == "Admin has no profile."

    def test_admin_empty_update_returns_400(self, service, storage):
        admin = User(
            id=uuid.uuid4(),
            email="admin@example.com",
            student_number=None,
            password_hash="hash",
            role="admin",
        )
        storage.users[admin.id] = admin

        with pytest.raises(HTTPException) as error:
            run(service.update_profile(admin.id))

        assert error.value.status_code == 400
        assert error.value.detail == "Admin has no profile."

    def test_admin_get_profile_returns_404(self, service, storage):
        admin = User(
            id=uuid.uuid4(),
            email="admin@example.com",
            student_number=None,
            password_hash="hash",
            role="admin",
        )
        storage.users[admin.id] = admin

        with pytest.raises(HTTPException) as error:
            run(service.get_profile(admin.id, "admin"))

        assert error.value.status_code == 404
        assert error.value.detail == "Admin has no profile."

    def test_missing_profile_returns_404(self, service, storage):
        register_student(service)
        user = next(iter(storage.users.values()))
        storage.student_profiles.clear()

        with pytest.raises(HTTPException) as error:
            run(service.update_profile(user.id, first_name="Пётр"))

        assert error.value.status_code == 404
        assert error.value.detail == "User profile not found"

    def test_update_missing_user_returns_404(self, service):
        with pytest.raises(HTTPException) as error:
            run(service.update_profile(uuid.uuid4(), first_name="Пётр"))

        assert error.value.status_code == 404

    def test_get_student_and_teacher_profiles(self, service, storage):
        register_student(service)
        student = next(iter(storage.users.values()))

        assert run(service.get_profile(student.id, "student")).first_name == "Иван"

        register_teacher(service)
        teacher = next(user for user in storage.users.values() if user.role == "teacher")

        assert run(service.get_profile(teacher.id, "teacher")).first_name == "Мария"
