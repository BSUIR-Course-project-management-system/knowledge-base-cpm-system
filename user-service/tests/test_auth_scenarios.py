from app.security import decode_token
from tests.conftest import (
    auth_header,
    login_payload,
    student_payload,
    teacher_payload,
)


class TestRegistration:
    def test_student_registration_creates_profile(self, client, storage):
        response = client.post("/auth/register/student", json=student_payload())

        assert response.status_code == 201
        body = response.json()
        assert body["access_token"]
        assert body["refresh_token"]

        user = next(iter(storage.users.values()))
        assert user.role == "student"
        assert user.student_number == "42170201"
        assert user.email == "student@example.com"

        profile = storage.student_profiles[user.id]
        assert profile.group == "421702"
        assert profile.first_name == "Иван"
        assert profile.surname == "Кулик"
        assert storage.teacher_profiles == {}

        token_payload = decode_token(body["access_token"])
        assert token_payload["sub"] == str(user.id)
        assert token_payload["role"] == "student"

    def test_teacher_registration_creates_profile_without_group(self, client, storage):
        response = client.post("/auth/register/teacher", json=teacher_payload())

        assert response.status_code == 201
        user = next(iter(storage.users.values()))
        assert user.role == "teacher"
        assert user.email == "teacher@example.com"
        assert user.student_number is None
        assert storage.student_profiles == {}

        profile = storage.teacher_profiles[user.id]
        assert profile.first_name == "Мария"
        assert profile.surname == "Петрова"

    def test_duplicate_email_registration_is_rejected(self, client):
        client.post("/auth/register/student", json=student_payload())

        response = client.post(
            "/auth/register/student",
            json=student_payload(student_number="42170202"),
        )

        assert response.status_code == 409
        assert response.json()["detail"] == "User with this email already exists."


class TestLoginSecurity:
    def test_unknown_user_and_wrong_password_are_indistinguishable(self, client):
        client.post("/auth/register/student", json=student_payload())

        wrong_password = client.post(
            "/auth/login",
            json=login_payload("42170201", "wrong-password"),
        )
        unknown_user = client.post(
            "/auth/login",
            json=login_payload("99999999", "Secret123!"),
        )

        assert wrong_password.status_code == 401
        assert unknown_user.status_code == 401
        assert wrong_password.json() == unknown_user.json()
        assert wrong_password.json() == {"detail": "Invalid credentials."}


class TestRefreshRotation:
    def test_refresh_keeps_family_and_revokes_old_token(self, client, storage):
        register = client.post("/auth/register/student", json=student_payload())
        old_refresh = register.json()["refresh_token"]
        old_payload = decode_token(old_refresh)

        response = client.post("/auth/refresh", json={"refresh_token": old_refresh})

        assert response.status_code == 200
        new_refresh = response.json()["refresh_token"]
        new_payload = decode_token(new_refresh)
        assert new_payload["family_id"] == old_payload["family_id"]
        assert new_payload["jti"] != old_payload["jti"]

        old_token = storage.tokens[old_payload["jti"]]
        assert old_token.revoked is True
        assert old_token.replaced_by_jti == new_payload["jti"]
        assert storage.tokens[new_payload["jti"]].revoked is False

    def test_reusing_revoked_token_revokes_entire_family(self, client, storage):
        register = client.post("/auth/register/student", json=student_payload())
        old_refresh = register.json()["refresh_token"]
        old_payload = decode_token(old_refresh)

        first_refresh = client.post(
            "/auth/refresh", json={"refresh_token": old_refresh}
        )
        new_refresh = first_refresh.json()["refresh_token"]
        new_payload = decode_token(new_refresh)

        replay = client.post("/auth/refresh", json={"refresh_token": old_refresh})

        assert replay.status_code == 401
        assert replay.json()["detail"] == "Token reuse detection."
        family_tokens = [
            token
            for token in storage.tokens.values()
            if token.family_id == old_payload["family_id"]
        ]
        assert len(family_tokens) == 2
        assert all(token.revoked for token in family_tokens)
        assert storage.tokens[new_payload["jti"]].revoked is True

        second_attempt = client.post(
            "/auth/refresh", json={"refresh_token": new_refresh}
        )
        assert second_attempt.status_code == 401


class TestProfilePermissions:
    def test_teacher_cannot_set_student_only_fields(self, client, storage):
        register = client.post("/auth/register/teacher", json=teacher_payload())
        access_token = register.json()["access_token"]
        user = next(iter(storage.users.values()))

        response = client.patch(
            "/me",
            json={"group": "421702"},
            headers=auth_header(access_token),
        )

        assert response.status_code == 400
        assert response.json()["detail"] == "Teacher cannot have group or technologies."
        assert storage.teacher_profiles[user.id].first_name == "Мария"
        assert storage.teacher_profiles[user.id].surname == "Петрова"

    def test_teacher_can_update_own_name(self, client):
        register = client.post("/auth/register/teacher", json=teacher_payload())
        access_token = register.json()["access_token"]

        response = client.patch(
            "/me",
            json={"first_name": "Анна"},
            headers=auth_header(access_token),
        )

        assert response.status_code == 200
        assert response.json()["first_name"] == "Анна"


class TestSessionRevocation:
    def test_admin_revokes_all_user_sessions(self, client, storage):
        register = client.post("/auth/register/student", json=student_payload())
        user = next(iter(storage.users.values()))
        first_login = client.post(
            "/auth/login", json=login_payload("42170201", "Secret123!")
        )
        second_login = client.post(
            "/auth/login", json=login_payload("42170201", "Secret123!")
        )

        refresh_tokens = [
            register.json()["refresh_token"],
            first_login.json()["refresh_token"],
            second_login.json()["refresh_token"],
        ]
        families = {decode_token(token)["family_id"] for token in refresh_tokens}
        assert len(families) == 3

        response = client.post(f"/admin/users/{user.id}/revoke-sessions")

        assert response.status_code == 200
        assert response.json() == {"revoked": 3}
        assert all(token.revoked for token in storage.tokens.values())

        for refresh_token in refresh_tokens:
            attempt = client.post(
                "/auth/refresh", json={"refresh_token": refresh_token}
            )
            assert attempt.status_code == 401


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.text == "ok"
