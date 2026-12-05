import uuid

from app.models import User
from app.security import generate_access_token
from tests.conftest import auth_header, student_payload, teacher_payload


def register_student(client, **overrides):
    return client.post("/auth/register/student", json=student_payload(**overrides))


def register_teacher(client, **overrides):
    return client.post("/auth/register/teacher", json=teacher_payload(**overrides))


class TestAdminUsers:
    def test_lists_registered_users(self, client, storage):
        register_student(client)
        register_teacher(client)

        response = client.get("/admin/users")

        assert response.status_code == 200
        assert len(response.json()) == 2
        assert {user["role"] for user in response.json()} == {"student", "teacher"}

    def test_returns_user_by_id(self, client, storage):
        register_student(client)
        user = next(iter(storage.users.values()))

        response = client.get(f"/admin/users/{user.id}")

        assert response.status_code == 200
        assert response.json()["email"] == "student@example.com"

    def test_unknown_user_returns_404(self, client):
        response = client.get("/admin/users/00000000-0000-0000-0000-000000000000")

        assert response.status_code == 404
        assert response.json()["detail"] == "User not found."

    def test_updates_email(self, client, storage):
        register_student(client)
        user = next(iter(storage.users.values()))

        response = client.patch(
            f"/admin/users/{user.id}", json={"email": "new@example.com"}
        )

        assert response.status_code == 200
        assert response.json()["email"] == "new@example.com"

    def test_update_to_existing_email_returns_409(self, client, storage):
        register_student(client)
        register_student(
            client, email="second@example.com", student_number="42170202"
        )
        first = next(user for user in storage.users.values() if user.email == "student@example.com")

        response = client.patch(
            f"/admin/users/{first.id}", json={"email": "second@example.com"}
        )

        assert response.status_code == 409

    def test_deletes_user(self, client, storage):
        register_student(client)
        user = next(iter(storage.users.values()))

        response = client.delete(f"/admin/users/{user.id}")

        assert response.status_code == 204
        assert storage.users == {}

    def test_delete_unknown_user_returns_404(self, client):
        response = client.delete("/admin/users/00000000-0000-0000-0000-000000000000")

        assert response.status_code == 404


class TestCurrentUser:
    def test_logout_revokes_current_session_family(self, client, storage):
        register = register_student(client)
        access_token = register.json()["access_token"]

        response = client.post("/auth/logout", headers=auth_header(access_token))

        assert response.status_code == 200
        assert response.json() == 1
        assert all(token.revoked for token in storage.tokens.values())

    def test_student_profile_is_returned(self, client):
        register = register_student(client)
        access_token = register.json()["access_token"]

        response = client.get("/me", headers=auth_header(access_token))

        assert response.status_code == 200
        assert response.json()["group"] == "421702"
        assert response.json()["first_name"] == "Иван"

    def test_admin_profile_returns_404_instead_of_500(self, client, storage):
        admin = User(
            id=uuid.uuid4(),
            email="admin@example.com",
            student_number=None,
            password_hash="hash",
            role="admin",
        )
        storage.users[admin.id] = admin
        access_token = generate_access_token(admin.id, admin.role, "family-1")

        response = client.get("/me", headers=auth_header(access_token))

        assert response.status_code == 404
        assert response.json()["detail"] == "Admin has no profile."

    def test_teacher_profile_is_returned(self, client):
        register = register_teacher(client)
        access_token = register.json()["access_token"]

        response = client.get("/me", headers=auth_header(access_token))

        assert response.status_code == 200
        assert response.json()["first_name"] == "Мария"
        assert "group" not in response.json()

    def test_profile_update_via_http(self, client):
        register = register_student(client)
        access_token = register.json()["access_token"]

        response = client.patch(
            "/me",
            json={"first_name": "Пётр", "technologies": ["Python", "FastAPI"]},
            headers=auth_header(access_token),
        )

        assert response.status_code == 200
        assert response.json()["first_name"] == "Пётр"
        assert response.json()["technologies"] == ["Python", "FastAPI"]
