"""HTTP-методы GatewayClient: пользователи, данные, поиск и записки."""

from __future__ import annotations

import mimetypes
from pathlib import Path
from typing import Any
from urllib.parse import quote

from interface.config import (
    DOCUMENTS_TIMEOUT,
    GENERATION_TIMEOUT,
    NOTES_CHECK_TIMEOUT,
)
from interface.errors import ApiError, AuthError


class EndpointsMixin:
    """Методы эндпоинтов, использующие ядро GatewayClient."""

    def login(self, login: str, password: str) -> dict[str, Any]:
        """Войти по логину и паролю.

        :param login: Email или номер зачётки.
        :param password: Пароль.
        :return: Ответ с токенами.
        """
        data = self._request_json(
            "POST",
            "/users/auth/login",
            json_body={"login": login, "password": password},
            auth=False,
            allow_refresh=False,
        )
        self._set_tokens(data)
        return data

    def register_student(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Зарегистрировать студента.

        :param payload: Данные регистрации.
        :return: Ответ с токенами.
        """
        data = self._request_json(
            "POST",
            "/users/register/students",
            json_body=payload,
            auth=False,
            allow_refresh=False,
        )
        self._set_tokens(data)
        return data

    def register_teacher(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Зарегистрировать преподавателя.

        :param payload: Данные регистрации.
        :return: Ответ с токенами.
        """
        data = self._request_json(
            "POST",
            "/users/register/teacher",
            json_body=payload,
            auth=False,
            allow_refresh=False,
        )
        self._set_tokens(data)
        return data

    def refresh(self) -> dict[str, Any]:
        """Обновить access- и refresh-токены.

        :return: Ответ с новыми токенами.
        :raises AuthError: Если обновить сессию не удалось.
        """
        if not self._refresh_token:
            self.clear_auth()
            raise AuthError("Нет refresh-токена. Войдите снова.")

        try:
            data = self._request_json(
                "POST",
                "/users/auth/refresh",
                json_body={"refresh_token": self._refresh_token},
                allow_refresh=False,
            )
        except AuthError:
            self.clear_auth()
            raise
        except ApiError as exc:
            if exc.status_code in (400, 401, 403):
                self.clear_auth()
            raise

        self._set_tokens(data)
        return data

    def logout(self) -> None:
        """Отозвать сессию на сервере и удалить токены локально."""
        try:
            self._request_json("POST", "/users/auth/logout")
        finally:
            self.clear_auth()

    def get_me(self) -> dict[str, Any]:
        """Получить профиль текущего пользователя."""
        return self._request_json("GET", "/users/me")

    def update_me(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Обновить профиль текущего пользователя.

        :param payload: Изменяемые поля профиля.
        :return: Обновлённый профиль.
        """
        return self._request_json("PATCH", "/users/me", json_body=payload)

    def refresh_storage(self) -> dict[str, Any]:
        """Запустить обновление данных из облака."""
        return self._request_json("POST", "/storage/refresh")

    def storage_status(self) -> dict[str, Any]:
        """Получить статус обновления данных."""
        return self._request_json("GET", "/storage/status")

    def list_groups(self) -> list[dict[str, Any]]:
        """Получить список групп со студентами."""
        return self._request_json("GET", "/storage/groups")

    def get_group(self, group_id: str) -> dict[str, Any]:
        """Получить одну группу.

        :param group_id: Идентификатор группы.
        """
        return self._request_json("GET", f"/storage/groups/{quote(group_id, safe='')}")

    def list_users(self, *, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
        """Получить список пользователей.

        :param limit: Размер страницы.
        :param offset: Смещение.
        """
        return self._request_json(
            "GET",
            "/users/admin/users",
            params={"limit": limit, "offset": offset},
        )

    def get_user(self, user_id: str) -> dict[str, Any]:
        """Получить пользователя по идентификатору."""
        return self._request_json(
            "GET", f"/users/admin/users/{quote(str(user_id), safe='')}"
        )

    def update_user(self, user_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        """Изменить пользователя.

        :param user_id: Идентификатор пользователя.
        :param fields: Изменяемые поля.
        """
        return self._request_json(
            "PATCH",
            f"/users/admin/users/{quote(str(user_id), safe='')}",
            json_body=fields,
        )

    def delete_user(self, user_id: str) -> None:
        """Удалить пользователя."""
        self._request_json(
            "DELETE", f"/users/admin/users/{quote(str(user_id), safe='')}"
        )

    def revoke_user_sessions(self, user_id: str) -> dict[str, Any]:
        """Отозвать все сессии пользователя."""
        return self._request_json(
            "POST",
            f"/users/admin/users/{quote(str(user_id), safe='')}/revoke-sessions",
        )

    def get_note_system(self) -> dict[str, Any]:
        """Получить системные данные листа задания."""
        return self._request_json("GET", "/notes/system")

    def replace_note_system(self, values: dict[str, Any]) -> dict[str, Any]:
        """Полностью заменить системные данные листа задания."""
        return self._request_json("PUT", "/notes/system", json_body=values)

    def patch_note_system(self, values: dict[str, Any]) -> dict[str, Any]:
        """Частично обновить системные данные листа задания."""
        return self._request_json("PATCH", "/notes/system", json_body=values)

    def get_note_rules(self) -> dict[str, Any]:
        """Получить действующий набор правил проверки записки."""
        return self._request_json("GET", "/notes/rules")

    def update_search_data(self) -> dict[str, Any]:
        """Запустить обновление поискового индекса."""
        return self._request_json("POST", "/search/update-data")

    def theme_generator_ready(self) -> Any:
        """Проверить готовность генератора тем."""
        return self._request_json("GET", "/theme-generation/ready")

    def get_topics(
        self,
        *,
        year: int | None = None,
        is_used: bool | None = None,
        curator: str | None = None,
        examiner: str | None = None,
        sort_by: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Получить страницу тем.

        :param year: Фильтр по году.
        :param is_used: Фильтр по занятости.
        :param curator: Фильтр по куратору.
        :param examiner: Фильтр по проверяющему.
        :param sort_by: Поле сортировки.
        :param limit: Размер страницы.
        :param offset: Смещение.
        :return: Страница с полями ``total`` и ``items``.
        """
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        for name, value in (
            ("year", year),
            ("is_used", is_used),
            ("curator", curator),
            ("examiner", examiner),
            ("sort_by", sort_by),
        ):
            if value is not None:
                params[name] = value
        return self._request_json("GET", "/storage/topics", params=params)

    def search_topic(
        self,
        query: str,
        *,
        n_results: int = 10,
        max_distance: float | None = None,
        is_used: bool | None = None,
        examiner: str | None = None,
        sort_by: str = "relevance",
    ) -> dict[str, Any]:
        """Подобрать темы по текстовому запросу.

        :param query: Поисковый запрос.
        :param n_results: Сколько результатов вернуть.
        :param max_distance: Максимальная дистанция.
        :param is_used: Фильтр по занятости.
        :param examiner: Фильтр по проверяющему или куратору.
        :param sort_by: Поле сортировки.
        :return: Ответ с полем ``results``.
        """
        body: dict[str, Any] = {
            "query": query,
            "n_results": n_results,
            "is_used": is_used,
            "examiner": examiner,
            "sort_by": sort_by,
        }
        if max_distance is not None:
            body["max_distance"] = max_distance
        return self._request_json("POST", "/search/topic", json_body=body)

    def search_interests(
        self,
        *,
        n_results: int = 10,
        max_distance: float | None = None,
        sort_by: str = "relevance",
    ) -> dict[str, Any]:
        """Подобрать темы по технологиям из профиля студента.

        :param n_results: Сколько результатов вернуть.
        :param max_distance: Максимальная дистанция.
        :param sort_by: Поле сортировки.
        :return: Ответ с полем ``results``.
        """
        body: dict[str, Any] = {"n_results": n_results, "sort_by": sort_by}
        if max_distance is not None:
            body["max_distance"] = max_distance
        return self._request_json("POST", "/search/interests", json_body=body)

    def search_documents(self, query: str, *, limit: int = 10) -> dict[str, Any]:
        """Найти научные публикации.

        :param query: Поисковый запрос.
        :param limit: Сколько результатов вернуть.
        :return: Ответ с полем ``results``.
        """
        return self._request_json(
            "POST",
            "/search/documents",
            json_body={"query": query, "limit": limit},
            timeout=DOCUMENTS_TIMEOUT,
        )

    def generate_schedule(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Сгенерировать расписание опроцентовок.

        :param payload: Поля ``examiner``, ``year``, ``start_date``,
            ``end_date``, ``duration_minutes``.
        :return: Ответ с полем ``schedule``.
        """
        return self._request_json(
            "POST",
            "/schedule/milestones",
            json_body=payload,
        )

    def generate_ideas(self, subject_area: str) -> dict[str, Any]:
        """Сгенерировать темы проектов по предметной области.

        :param subject_area: Предметная область.
        :return: Ответ с полем ``ideas``.
        """
        return self._request_json(
            "POST",
            "/theme-generation/generate",
            json_body={"subject_area": subject_area},
            timeout=GENERATION_TIMEOUT,
        )

    def get_note_fields(self) -> dict[str, Any]:
        """Получить описание полей листа задания."""
        return self._request_json("GET", "/notes/fields")

    def generate_note(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Сгенерировать файлы листа задания.

        :param payload: Поля студента.
        :return: Ответ с полем ``files``.
        """
        return self._request_json(
            "POST",
            "/notes/generate",
            json_body=payload,
        )

    def list_note_files(self) -> dict[str, Any]:
        """Получить список сгенерированных файлов."""
        return self._request_json("GET", "/notes/files")

    def download_note_file(self, name: str) -> bytes:
        """Скачать сгенерированный файл.

        :param name: Имя файла из списка.
        :return: Содержимое файла.
        """
        response = self._request(
            "GET",
            f"/notes/files/{quote(name, safe='')}",
        )
        return response.content

    def check_note(self, paths: list[Path]) -> dict[str, Any]:
        """Отправить несколько .tex-файлов на проверку.

        :param paths: Пути к .tex-файлам разделов.
        :return: Ответ с замечаниями.
        """
        files = []
        for path in paths:
            media_type = mimetypes.guess_type(path.name)[0]
            files.append(
                (
                    "files",
                    (
                        path.name,
                        path.read_bytes(),
                        media_type or "application/octet-stream",
                    ),
                )
            )
        return self._request_json(
            "POST",
            "/notes/check",
            files=files,
            timeout=NOTES_CHECK_TIMEOUT,
        )

    def check_note_file(self, path: Path) -> dict[str, Any]:
        """Отправить один файл записки на проверку.

        :param path: Путь к PDF, .tex или ZIP.
        :return: Ответ с замечаниями.
        """
        media_type = mimetypes.guess_type(path.name)[0]
        files = [
            (
                "file",
                (
                    path.name,
                    path.read_bytes(),
                    media_type or "application/octet-stream",
                ),
            )
        ]
        return self._request_json(
            "POST",
            "/notes/check-file",
            files=files,
            timeout=NOTES_CHECK_TIMEOUT,
        )
