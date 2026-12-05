"""Административные команды: данные, пользователи, правила."""

from __future__ import annotations

import uuid
from typing import Any

from interface.client import GatewayClient
from interface.ui import prompts

STORAGE_REFRESH = "Обновить данные из облака"
STORAGE_STATUS = "Статус обновления данных"
USERS = "Пользователи"
SYSTEM = "Системные данные листа задания"
RULES = "Правила проверки записки"
GROUPS = "Группы и студенты"
SEARCH_UPDATE = "Обновить поисковый индекс"
THEME_READY = "Проверить готовность генератора тем"

ADMIN_ACTIONS = [
    STORAGE_REFRESH,
    STORAGE_STATUS,
    USERS,
    SYSTEM,
    RULES,
    GROUPS,
    SEARCH_UPDATE,
    THEME_READY,
]

USER_VIEW = "Показать пользователя"
USER_ROLE = "Изменить роль"
USER_REVOKE = "Отозвать сессии"
USER_DELETE = "Удалить пользователя"
USER_BACK = "Назад"

USER_ACTIONS = [USER_VIEW, USER_ROLE, USER_REVOKE, USER_DELETE, USER_BACK]

SYSTEM_LABELS = {
    "year": "Год",
    "specialty_code": "Код специальности",
    "topic_prefix": "Префикс темы",
    "submission_date": "Дата сдачи",
    "date_task_assign": "Дата выдачи задания",
    "semester_numb": "Номер семестра",
    "course_project_subject": "Дисциплина",
    "department_head": "Заведующий кафедрой",
    "note_section_prefixes": "Префиксы разделов (через запятую)",
    "note_blank_rows": "Пустые строки",
}

SYSTEM_PATCH = "Изменить отдельные поля"
SYSTEM_REPLACE = "Заменить полностью"
SYSTEM_BACK = "Назад"

SYSTEM_ACTIONS = [SYSTEM_PATCH, SYSTEM_REPLACE, SYSTEM_BACK]


def prompt_system_action() -> str:
    """Выбрать способ изменения системных данных.

    :return: Название действия.
    """
    return prompts.select("Системные данные листа задания:", SYSTEM_ACTIONS)


def prompt_action() -> str:
    """Выбрать административное действие.

    :return: Название действия.
    """
    return prompts.select("Администрирование:", ADMIN_ACTIONS)


def refresh_storage(client: GatewayClient) -> dict[str, Any]:
    """Запустить обновление данных из облака."""
    return client.refresh_storage()


def storage_status(client: GatewayClient) -> dict[str, Any]:
    """Получить статус обновления данных."""
    return client.storage_status()


def is_refresh_running(response: dict[str, Any]) -> bool:
    """Идёт ли обновление данных.

    :param response: Ответ ``/storage/refresh`` или ``/storage/status``.
    :return: ``True`` для статусов ``started`` и ``running``.
    """
    return response.get("status") in ("started", "running")


def list_users(client: GatewayClient) -> list[dict[str, Any]]:
    """Получить список пользователей."""
    return client.list_users()


def prompt_user_action() -> str:
    """Выбрать действие с пользователями.

    :return: Название действия.
    """
    return prompts.select("Пользователи:", USER_ACTIONS)


def validate_user_id(value: str) -> bool | str:
    """Проверить UUID пользователя.

    :param value: Введённое значение.
    :return: ``True`` либо текст ошибки.
    """
    try:
        uuid.UUID(value.strip())
    except (ValueError, TypeError):
        return "Введите корректный UUID пользователя."
    return True


def prompt_user_id() -> str:
    """Запросить идентификатор пользователя.

    :return: UUID строкой.
    """
    return prompts.text("ID пользователя:", validate=validate_user_id).strip()


def prompt_role() -> str:
    """Выбрать новую роль пользователя.

    :return: Название роли.
    """
    return prompts.select(
        "Новая роль:",
        ["student", "teacher", "admin"],
    )


def get_user(client: GatewayClient, user_id: str) -> dict[str, Any]:
    """Получить пользователя по идентификатору."""
    return client.get_user(user_id)


def update_user_role(client: GatewayClient, user_id: str, role: str) -> dict[str, Any]:
    """Изменить роль пользователя."""
    return client.update_user(user_id, {"role": role})


def revoke_user_sessions(client: GatewayClient, user_id: str) -> dict[str, Any]:
    """Отозвать все сессии пользователя."""
    return client.revoke_user_sessions(user_id)


def delete_user(client: GatewayClient, user_id: str) -> None:
    """Удалить пользователя."""
    client.delete_user(user_id)


def get_system(client: GatewayClient) -> dict[str, Any]:
    """Получить системные данные листа задания."""
    return client.get_note_system()


def get_system_fields(client: GatewayClient) -> dict[str, Any]:
    """Получить описание системных полей.

    :return: Словарь ``system`` из ответа ``/notes/fields``.
    """
    response = client.get_note_fields()
    return response.get("system") or {}


def _format_value(value: Any) -> str:
    """Показать текущее значение системного поля.

    :param value: Значение.
    :return: Строка для значения по умолчанию.
    """
    if isinstance(value, (list, tuple)):
        return ", ".join(str(item) for item in value)
    return "" if value is None else str(value)


def _parse_value(spec: dict[str, Any], raw: str) -> Any:
    """Разобрать введённое значение системного поля.

    :param spec: Описание поля.
    :param raw: Введённый текст.
    :return: Значение для API.
    """
    field_type = spec.get("type")
    if field_type == "sys_int":
        return int(raw.strip())
    if field_type == "sys_list":
        return [item.strip() for item in raw.split(",") if item.strip()]
    return raw.strip()


def _validate_system_value(spec: dict[str, Any], raw: str) -> bool | str:
    """Проверить ввод системного поля.

    :param spec: Описание поля.
    :param raw: Введённый текст.
    :return: ``True`` либо текст ошибки.
    """
    if spec.get("type") == "sys_int" and not raw.strip().isdigit():
        return "Введите целое число."
    return True


def prompt_system_patch(
    fields: dict[str, Any], current: dict[str, Any]
) -> dict[str, Any]:
    """Запросить изменяемые системные поля.

    :param fields: Описания системных полей.
    :param current: Текущие значения.
    :return: Только изменённые поля.
    """
    values: dict[str, Any] = {}
    for name, spec in fields.items():
        default = _format_value(current.get(name))
        raw = prompts.text(
            f"{SYSTEM_LABELS.get(name, name)} (Enter — оставить):",
            default=default,
            validate=lambda value, s=spec: _validate_system_value(s, value),
        )
        if raw.strip() == default.strip():
            continue
        values[name] = _parse_value(spec, raw)
    return values


def prompt_system_replace(
    fields: dict[str, Any], current: dict[str, Any]
) -> dict[str, Any]:
    """Запросить полный набор системных полей.

    :param fields: Описания системных полей.
    :param current: Текущие значения.
    :return: Полный набор значений.
    """
    values: dict[str, Any] = {}
    for name, spec in fields.items():
        default = _format_value(current.get(name))
        raw = prompts.text(
            f"{SYSTEM_LABELS.get(name, name)}:",
            default=default,
            validate=lambda value, s=spec: _validate_system_value(s, value),
        )
        values[name] = _parse_value(spec, raw)
    return values


def patch_system(client: GatewayClient, values: dict[str, Any]) -> dict[str, Any]:
    """Частично обновить системные данные."""
    return client.patch_note_system(values)


def replace_system(client: GatewayClient, values: dict[str, Any]) -> dict[str, Any]:
    """Полностью заменить системные данные."""
    return client.replace_note_system(values)


def get_rules(client: GatewayClient) -> dict[str, Any]:
    """Получить набор правил проверки записки."""
    return client.get_note_rules()


def list_groups(client: GatewayClient) -> list[dict[str, Any]]:
    """Получить группы со студентами."""
    return client.list_groups()


def prompt_group_id(groups: list[dict[str, Any]]) -> str:
    """Выбрать группу из списка.

    :param groups: Список групп.
    :return: Идентификатор группы.
    """
    group_ids = [str(group.get("group_id")) for group in groups]
    return prompts.select("Группа:", group_ids)


def get_group(client: GatewayClient, group_id: str) -> dict[str, Any]:
    """Получить одну группу."""
    return client.get_group(group_id)


def update_search_data(client: GatewayClient) -> dict[str, Any]:
    """Обновить поисковый индекс."""
    return client.update_search_data()


def theme_ready(client: GatewayClient) -> Any:
    """Проверить готовность генератора тем."""
    return client.theme_generator_ready()
