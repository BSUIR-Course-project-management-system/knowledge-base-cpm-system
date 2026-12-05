import uuid
from unittest.mock import AsyncMock, MagicMock, patch

from tests.conftest import auth_headers, student_payload

SYSTEM_RESPONSE = {
    "values": {"year": "2026"},
    "revision": 1,
    "updated_at": "2026-01-01T00:00:00",
}
CHECK_RESPONSE = {
    "findings": [],
    "rule_set_version": "1.0",
    "stats": {},
    "document": {"source_type": "pdf", "files": [], "pages": 1},
}


def idea(index: int) -> dict:
    return {
        "title": f"Проект {index}",
        "description": "Описание программной системы, решающей прикладную задачу.",
        "goal": "Создать работающий прототип системы.",
        "recommended_functionality": ["Первая", "Вторая", "Третья"],
    }


class TestNotesRoutes:
    def test_get_fields(self, client):
        proxy = AsyncMock(return_value={"system": {}, "student": {}})

        with patch("app.api.routers.notes.request_service", proxy):
            response = client.get("/api/notes/fields", headers=auth_headers("student"))

        assert response.status_code == 200
        assert response.json() == {"system": {}, "student": {}}

    def test_get_system(self, client):
        proxy = AsyncMock(return_value=SYSTEM_RESPONSE)

        with patch("app.api.routers.notes.request_service", proxy):
            response = client.get("/api/notes/system", headers=auth_headers("admin"))

        assert response.status_code == 200
        assert response.json()["revision"] == 1

    def test_put_and_patch_system(self, client):
        proxy = AsyncMock(return_value=SYSTEM_RESPONSE)

        with patch("app.api.routers.notes.request_service", proxy):
            put_response = client.put(
                "/api/notes/system",
                json={"year": "2026"},
                headers=auth_headers("admin"),
            )
            patch_response = client.patch(
                "/api/notes/system",
                json={"year": "2027"},
                headers=auth_headers("admin"),
            )

        assert put_response.status_code == 200
        assert patch_response.status_code == 200
        put_call, patch_call = proxy.await_args_list
        assert put_call.args[0] == "PUT"
        assert put_call.kwargs["body"] == {"year": "2026"}
        assert patch_call.args[0] == "PATCH"
        assert patch_call.kwargs["body"] == {"year": "2027"}

    def test_generate_note(self, client):
        proxy = AsyncMock(
            return_value={
                "files": [],
                "system_revision": 1,
                "system_updated_at": "2026-01-01T00:00:00",
            }
        )

        with patch("app.api.routers.notes.request_service", proxy):
            response = client.post(
                "/api/notes/generate",
                json={"project_system_name": "Решатель задач"},
                headers=auth_headers("student"),
            )

        assert response.status_code == 200
        assert response.json()["system_revision"] == 1

    def test_list_files(self, client):
        proxy = AsyncMock(return_value={"files": []})

        with patch("app.api.routers.notes.request_service", proxy):
            response = client.get("/api/notes/files", headers=auth_headers("student"))

        assert response.status_code == 200
        assert response.json() == {"files": []}

    def test_download_file_returns_raw_content(self, client):
        proxy = AsyncMock(return_value=MagicMock(content=b"\\documentclass{article}"))

        with patch("app.api.routers.notes.request_service", proxy):
            response = client.get(
                "/api/notes/files/note.tex", headers=auth_headers("student")
            )

        assert response.status_code == 200
        assert response.content == b"\\documentclass{article}"
        assert "note.tex" in response.headers["content-disposition"]

    def test_check_note_uploads_file(self, client):
        proxy = AsyncMock(return_value=CHECK_RESPONSE)

        with patch("app.api.routers.notes.request_service", proxy):
            response = client.post(
                "/api/notes/check",
                files={"file": ("note.pdf", b"%PDF-1.4", "application/pdf")},
                headers=auth_headers("student"),
            )

        assert response.status_code == 200
        _, kwargs = proxy.await_args
        assert kwargs["files"][0][0] == "files"
        assert kwargs["files"][0][1][0] == "note.pdf"
        assert kwargs["timeout"] == 60

    def test_check_single_file_endpoint(self, client):
        proxy = AsyncMock(return_value=CHECK_RESPONSE)

        with patch("app.api.routers.notes.request_service", proxy):
            response = client.post(
                "/api/notes/check-file",
                files={"file": ("note.pdf", b"%PDF-1.4", "application/pdf")},
                headers=auth_headers("student"),
            )

        assert response.status_code == 200
        assert proxy.await_args.kwargs["timeout"] == 60

    def test_get_rules(self, client):
        proxy = AsyncMock(return_value={"rules": []})

        with patch("app.api.routers.notes.request_service", proxy):
            response = client.get("/api/notes/rules", headers=auth_headers("admin"))

        assert response.status_code == 200
        assert response.json() == {"rules": []}


class TestSearchRoutes:
    def test_search_by_topic(self, client):
        proxy = AsyncMock(return_value={"results": []})

        with patch("app.api.routers.search.request_service", proxy):
            response = client.post(
                "/api/search/topic",
                json={"query": "python"},
                headers=auth_headers("student"),
            )

        assert response.status_code == 200
        assert proxy.await_args.args[1].endswith("/search/topic")

    def test_search_documents(self, client):
        proxy = AsyncMock(
            return_value={"query": "python", "model": "bge-m3", "total": 0, "results": []}
        )

        with patch("app.api.routers.search.request_service", proxy):
            response = client.post(
                "/api/search/documents",
                json={"query": "python", "limit": 5},
                headers=auth_headers("student"),
            )

        assert response.status_code == 200
        assert response.json()["model"] == "bge-m3"
        assert proxy.await_args.kwargs["timeout"] == 180

    def test_search_by_interests_uses_profile_technologies(self, client):
        proxy = AsyncMock(
            side_effect=[
                {"technologies": ["Python", "FastAPI"]},
                {"results": []},
            ]
        )

        with patch("app.api.routers.search.request_service", proxy):
            response = client.post(
                "/api/search/interests",
                json={"n_results": 3},
                headers=auth_headers("student"),
            )

        assert response.status_code == 200
        first_call, second_call = proxy.await_args_list
        assert first_call.args == (
            "GET",
            "http://user-service:8001/me",
        )
        assert second_call.kwargs["body"]["interests"] == ["Python", "FastAPI"]
        assert second_call.kwargs["body"]["n_results"] == 3

    def test_update_data(self, client):
        proxy = AsyncMock(
            return_value={"status": "success", "message": "ok", "updated": 2}
        )

        with patch("app.api.routers.search.request_service", proxy):
            response = client.post(
                "/api/search/update-data", headers=auth_headers("admin")
            )

        assert response.status_code == 200
        assert response.json()["updated"] == 2


class TestStorageRoutes:
    def test_refresh_and_status(self, client):
        proxy = AsyncMock(return_value={"status": "ok"})

        with patch("app.api.routers.data_storage.request_service", proxy):
            refresh = client.post(
                "/api/storage/refresh", headers=auth_headers("admin")
            )
            status = client.get("/api/storage/status", headers=auth_headers("admin"))

        assert refresh.status_code == 202
        assert status.status_code == 200
        assert proxy.await_args_list[0].args[1].endswith("/cache/refresh")
        assert proxy.await_args_list[1].args[1].endswith("/cache/status")

    def test_list_and_get_groups(self, client):
        proxy = AsyncMock(
            side_effect=[[], {"group_id": "421702", "students": []}]
        )

        with patch("app.api.routers.data_storage.request_service", proxy):
            groups = client.get("/api/storage/groups", headers=auth_headers("student"))
            group = client.get(
                "/api/storage/groups/421702", headers=auth_headers("student")
            )

        assert groups.status_code == 200
        assert group.status_code == 200
        assert proxy.await_args_list[1].args[1].endswith("/groups/421702")

    def test_list_topics_forwards_filters_and_pagination(self, client):
        proxy = AsyncMock(return_value={"total": 0, "items": []})

        with patch("app.api.routers.data_storage.request_service", proxy):
            response = client.get(
                "/api/storage/topics?year=2027&sort_by=grade&limit=10&offset=20",
                headers=auth_headers("admin"),
            )

        assert response.status_code == 200
        assert proxy.await_args.kwargs["params"] == {
            "year": 2027,
            "sort_by": "grade",
            "limit": 10,
            "offset": 20,
        }


class TestThemeRoutes:
    def test_ready(self, client):
        proxy = MagicMock(return_value={"status": "ready"})

        with patch("app.api.routers.theme_generator.request_service", proxy):
            response = client.get(
                "/api/theme-generation/ready", headers=auth_headers("admin")
            )

        assert response.status_code == 200
        assert response.json() == {"status": "ready"}

    def test_generate_ideas(self, client):
        proxy = AsyncMock(
            return_value={
                "subject_area": "Экология",
                "ideas": [idea(i) for i in range(5)],
            }
        )

        with patch("app.api.routers.theme_generator.request_service", proxy):
            response = client.post(
                "/api/theme-generation/generate",
                json={"subject_area": "Экология"},
                headers=auth_headers("student"),
            )

        assert response.status_code == 200
        assert len(response.json()["ideas"]) == 5
        assert proxy.await_args.kwargs["timeout"] == 300


class TestUserAdminRoutes:
    def test_register_teacher_and_login(self, client):
        proxy = AsyncMock(
            return_value={"access_token": "access", "refresh_token": "refresh"}
        )
        teacher = student_payload(role="teacher")
        teacher.pop("group")
        teacher.pop("student_number")

        with patch("app.api.routers.user.request_service", proxy):
            register = client.post("/api/users/register/teacher", json=teacher)
            login = client.post(
                "/api/users/auth/login",
                json={"login": "teacher@example.com", "password": "Secret123!"},
            )

        assert register.status_code == 200
        assert login.status_code == 200
        assert proxy.await_args_list[0].args[1].endswith("/auth/register/teacher")

    def test_logout_and_refresh(self, client):
        proxy = AsyncMock(side_effect=[1, {"access_token": "a", "refresh_token": "r"}])
        headers = auth_headers("student")

        with patch("app.api.routers.user.request_service", proxy):
            logout = client.post("/api/users/auth/logout", headers=headers)
            refresh = client.post(
                "/api/users/auth/refresh",
                json={"refresh_token": "old"},
                headers=headers,
            )

        assert logout.status_code == 200
        assert logout.json() == 1
        assert refresh.status_code == 200

    def test_admin_user_management(self, client):
        user_id = uuid.uuid4()
        user = {
            "id": str(user_id),
            "email": "user@example.com",
            "student_number": None,
            "role": "teacher",
        }
        proxy = AsyncMock(side_effect=[user, user, user, {"revoked": 1}])

        with patch("app.api.routers.user.request_service", proxy):
            get_user = client.get(
                f"/api/users/admin/users/{user_id}", headers=auth_headers("admin")
            )
            update_user = client.patch(
                f"/api/users/admin/users/{user_id}",
                json={"email": "new@example.com"},
                headers=auth_headers("admin"),
            )
            delete_user = client.delete(
                f"/api/users/admin/users/{user_id}", headers=auth_headers("admin")
            )
            revoke = client.post(
                f"/api/users/admin/users/{user_id}/revoke-sessions",
                headers=auth_headers("admin"),
            )

        assert get_user.status_code == 200
        assert update_user.status_code == 200
        assert delete_user.status_code == 204
        assert revoke.json() == {"revoked": 1}
        assert proxy.await_args_list[1].kwargs["body"] == {"email": "new@example.com"}
        assert proxy.await_args_list[2].args[0] == "DELETE"

    def test_update_profile(self, client):
        proxy = AsyncMock(
            return_value={
                "first_name": "Пётр",
                "surname": "Кулик",
                "middle_name": None,
                "group": "421702",
                "technologies": [],
            }
        )

        with patch("app.api.routers.user.request_service", proxy):
            response = client.patch(
                "/api/users/me",
                json={"first_name": "Пётр"},
                headers=auth_headers("student"),
            )

        assert response.status_code == 200
        assert proxy.await_args.kwargs["body"] == {"first_name": "Пётр"}
