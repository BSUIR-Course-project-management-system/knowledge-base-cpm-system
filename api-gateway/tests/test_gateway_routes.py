from unittest.mock import AsyncMock, patch

from fastapi import HTTPException

from app.config import settings
from tests.conftest import auth_headers, make_token, schedule_payload, student_payload


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.text == "ok"


class TestUserProxy:
    def test_student_registration_is_proxied(self, client):
        proxy = AsyncMock(
            return_value={"access_token": "access", "refresh_token": "refresh"}
        )
        payload = student_payload()

        with patch("app.api.routers.user.request_service", proxy):
            response = client.post("/api/users/register/students", json=payload)

        assert response.status_code == 200
        assert response.json() == {
            "access_token": "access",
            "refresh_token": "refresh",
        }
        args, kwargs = proxy.await_args
        assert args == ("POST", f"{settings.USER_SERVICE_URL}/auth/register/student")
        assert kwargs["body"]["email"] == "student@example.com"
        assert kwargs["body"]["student_number"] == "42170201"

    def test_weak_password_is_rejected_before_proxying(self, client):
        proxy = AsyncMock()
        payload = student_payload(password="secret123", password_confirm="secret123")

        with patch("app.api.routers.user.request_service", proxy):
            response = client.post("/api/users/register/students", json=payload)

        assert response.status_code == 422
        assert "uppercase letter" in response.text
        proxy.assert_not_awaited()

    def test_login_is_proxied(self, client):
        proxy = AsyncMock(
            return_value={"access_token": "access", "refresh_token": "refresh"}
        )

        with patch("app.api.routers.user.request_service", proxy):
            response = client.post(
                "/api/users/auth/login",
                json={"login": "42170201", "password": "Secret123!"},
            )

        assert response.status_code == 200
        args, kwargs = proxy.await_args
        assert args == ("POST", f"{settings.USER_SERVICE_URL}/auth/login")
        assert kwargs["body"] == {"login": "42170201", "password": "Secret123!"}

    def test_me_forwards_authorization_header(self, client):
        proxy = AsyncMock(
            return_value={
                "first_name": "Иван",
                "surname": "Кулик",
                "middle_name": "Сергеевич",
                "group": "421702",
                "technologies": [],
            }
        )
        headers = auth_headers("student")

        with patch("app.api.routers.user.request_service", proxy):
            response = client.get("/api/users/me", headers=headers)

        assert response.status_code == 200
        assert response.json()["group"] == "421702"
        args, kwargs = proxy.await_args
        assert args == ("GET", f"{settings.USER_SERVICE_URL}/me")
        assert kwargs["headers"]["authorization"] == headers["Authorization"]

    def test_me_rejects_token_with_invalid_signature(self, client):
        token = make_token(secret="wrong-secret")

        response = client.get(
            "/api/users/me",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 401

    def test_me_rejects_role_that_is_not_listed(self, client):
        response = client.get("/api/users/me", headers=auth_headers("guest"))

        assert response.status_code == 403

    def test_admin_list_is_forbidden_for_student(self, client):
        proxy = AsyncMock(return_value=[])

        with patch("app.api.routers.user.request_service", proxy):
            response = client.get(
                "/api/users/admin/users",
                headers=auth_headers("student"),
            )

        assert response.status_code == 403
        proxy.assert_not_awaited()

    def test_admin_list_is_available_for_admin(self, client):
        proxy = AsyncMock(return_value=[])

        with patch("app.api.routers.user.request_service", proxy):
            response = client.get(
                "/api/users/admin/users?limit=10&offset=0",
                headers=auth_headers("admin"),
            )

        assert response.status_code == 200
        assert response.json() == []
        args, kwargs = proxy.await_args
        assert args == ("GET", f"{settings.USER_SERVICE_URL}/admin/users")
        assert kwargs["params"] == {"limit": 10, "offset": 0}

    def test_upstream_error_is_returned_to_client(self, client):
        proxy = AsyncMock(
            side_effect=HTTPException(
                status_code=409,
                detail="User with this email already exists.",
            )
        )

        with patch("app.api.routers.user.request_service", proxy):
            response = client.post(
                "/api/users/register/students",
                json=student_payload(),
            )

        assert response.status_code == 409
        assert response.json()["detail"] == "User with this email already exists."


class TestScheduleProxy:
    def test_generate_schedule_requires_teacher_role(self, client):
        proxy = AsyncMock(return_value={"schedule": []})

        with patch("app.api.routers.schedule.request_service", proxy):
            response = client.post(
                "/api/schedule/milestones",
                json=schedule_payload(),
                headers=auth_headers("student"),
            )

        assert response.status_code == 403
        proxy.assert_not_awaited()

    def test_generate_schedule_is_proxied(self, client):
        proxy = AsyncMock(return_value={"schedule": ["2027-03-02T15:00:00"]})

        with patch("app.api.routers.schedule.request_service", proxy):
            response = client.post(
                "/api/schedule/milestones",
                json=schedule_payload(),
                headers=auth_headers("teacher"),
            )

        assert response.status_code == 200
        assert response.json() == {"schedule": ["2027-03-02T15:00:00"]}
        args, kwargs = proxy.await_args
        assert args == ("POST", f"{settings.SCHEDULE_SERVICE}/milestone-schedule")
        assert kwargs["body"]["examiner"] == "Петров П.П."
        assert kwargs["body"]["start_date"] == "2027-03-01T15:00:00"
