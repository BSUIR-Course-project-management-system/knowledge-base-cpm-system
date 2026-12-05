"""Отрисовка административных данных."""

from __future__ import annotations

import json
from typing import Any, Mapping

from rich.console import Console
from rich.markup import escape
from rich.table import Table
from rich.text import Text

from interface.ui import console as ui_console
from interface.ui.render import _text

SYSTEM_LABELS = {
    "year": "Год",
    "specialty_code": "Код специальности",
    "topic_prefix": "Префикс темы",
    "submission_date": "Дата сдачи",
    "date_task_assign": "Дата выдачи задания",
    "semester_numb": "Номер семестра",
    "course_project_subject": "Дисциплина",
    "department_head": "Заведующий кафедрой",
    "note_section_prefixes": "Префиксы разделов",
    "note_blank_rows": "Пустые строки",
}


def render_refresh(console: Console, response: Mapping[str, Any]) -> None:
    """Показать статус обновления данных.

    :param console: Консоль для вывода.
    :param response: Ответ ``/storage/refresh`` или ``/storage/status``.
    """
    status = str(response.get("status") or "неизвестно")
    style = "bold green" if status == "ok" else "bold yellow"
    console.rule("Обновление данных", style="blue", characters="=")
    console.print(Text(f"Статус: {status}", style=style))
    console.print(f"Записей: {_text(response.get('record_count'), '0')}")
    if response.get("updated_at"):
        console.print(f"Обновлено: {_text(response.get('updated_at'))}")


def _profile_name(user: Mapping[str, Any]) -> str:
    """Собрать ФИО из профиля пользователя.

    :param user: Пользователь из ``/users/admin/users``.
    :return: ФИО или прочерк.
    """
    profile = user.get("student_profile") or user.get("teacher_profile") or {}
    parts = [
        profile.get("surname"),
        profile.get("first_name"),
        profile.get("middle_name"),
    ]
    return " ".join(str(part) for part in parts if part) or "—"


def render_users(console: Console, users: list[Mapping[str, Any]]) -> None:
    """Показать список пользователей.

    :param console: Консоль для вывода.
    :param users: Список пользователей.
    """
    console.rule("Пользователи", style="blue", characters="=")
    if not users:
        console.print(f"[{ui_console.WARNING}]Пользователи не найдены.[/]")
        return

    table = Table(
        header_style="bold cyan",
        border_style="blue",
        show_lines=True,
    )
    table.add_column("ID", overflow="fold")
    table.add_column("Email", overflow="fold")
    table.add_column("Зачётка", width=10)
    table.add_column("Роль", width=10)
    table.add_column("ФИО", overflow="fold")
    table.add_column("Группа", width=9)

    for user in users:
        student_profile = user.get("student_profile") or {}
        table.add_row(
            _text(user.get("id"), "—"),
            _text(user.get("email"), "—"),
            _text(user.get("student_number"), "—"),
            _text(user.get("role"), "—"),
            _text(_profile_name(user), "—"),
            _text(student_profile.get("group"), "—"),
        )
    console.print(table)


def render_groups(console: Console, groups: list[Mapping[str, Any]]) -> None:
    """Показать список групп.

    :param console: Консоль для вывода.
    :param groups: Список групп.
    """
    console.rule("Группы", style="blue", characters="=")
    if not groups:
        console.print(f"[{ui_console.WARNING}]Группы не найдены.[/]")
        return

    table = Table(header_style="bold cyan", border_style="blue")
    table.add_column("Группа", overflow="fold")
    table.add_column("Студентов", justify="right", width=10)
    for group in groups:
        table.add_row(
            _text(group.get("group_id"), "—"),
            str(len(group.get("students") or [])),
        )
    console.print(table)


def render_group(console: Console, group: Mapping[str, Any]) -> None:
    """Показать студентов группы.

    :param console: Консоль для вывода.
    :param group: Группа из ``/storage/groups/{id}``.
    """
    console.rule(f"Группа {group.get('group_id', '')}", style="blue", characters="=")
    students = list(group.get("students") or [])
    if not students:
        console.print(f"[{ui_console.WARNING}]В группе нет студентов.[/]")
        return

    table = Table(
        header_style="bold cyan",
        border_style="blue",
        show_lines=True,
    )
    table.add_column("№", justify="right", width=3)
    table.add_column("ФИО", overflow="fold")
    table.add_column("Тема", overflow="fold")
    table.add_column("Куратор", overflow="fold")
    table.add_column("Проверяющий", overflow="fold")
    table.add_column("Принята", width=8)

    for student in students:
        table.add_row(
            str(student.get("number") or ""),
            _text(student.get("name"), "—"),
            _text(student.get("topic_title"), "—"),
            _text(student.get("curator"), "—"),
            _text(student.get("examiner"), "—"),
            "Да" if student.get("is_topic_accepted") else "Нет",
        )
    console.print(table)


def render_system_values(console: Console, response: Mapping[str, Any]) -> None:
    """Показать системные данные листа задания.

    :param console: Консоль для вывода.
    :param response: Ответ ``GET /notes/system``.
    """
    values = response.get("values") or {}
    console.rule("Системные данные листа задания", style="blue", characters="=")

    table = Table(header_style="bold cyan", border_style="blue")
    table.add_column("Поле", overflow="fold")
    table.add_column("Значение", overflow="fold")
    for name, value in values.items():
        if isinstance(value, (list, tuple)):
            value = ", ".join(str(item) for item in value)
        table.add_row(
            _text(SYSTEM_LABELS.get(name, name), name),
            _text(value, "—"),
        )
    console.print(table)
    console.print(f"Ревизия: {_text(response.get('revision'), '—')}")
    console.print(f"Обновлено: {_text(response.get('updated_at'), '—')}")


def render_rules(console: Console, response: Mapping[str, Any]) -> None:
    """Показать набор правил проверки записки.

    :param console: Консоль для вывода.
    :param response: Ответ ``GET /notes/rules``.
    """
    console.rule("Правила проверки записки", style="blue", characters="=")
    console.print(f"Набор: {_text(response.get('rule_set_id'), '—')}")
    console.print(f"Версия: {_text(response.get('version'), '—')}")

    documents = list(response.get("source_documents") or [])
    if documents:
        console.print("Источники:")
        for document in documents:
            console.print(
                f"  • {_text(document.get('title'), '—')} "
                f"({_text(document.get('revision'), '—')})"
            )

    rules = list(response.get("rules") or [])
    if not rules:
        console.print(f"[{ui_console.WARNING}]Правила не найдены.[/]")
        return

    table = Table(
        header_style="bold cyan",
        border_style="blue",
        show_lines=True,
    )
    table.add_column("Правило", width=20, overflow="fold")
    table.add_column("Категория", width=13)
    table.add_column("Уровень", width=9)
    table.add_column("Статус", width=14)
    table.add_column("Описание", overflow="fold")
    table.add_column("Требование", overflow="fold")

    for rule in rules:
        severity = str(rule.get("severity") or "")
        table.add_row(
            _text(rule.get("rule_id"), "—"),
            _text(rule.get("category"), "—"),
            Text(
                severity,
                style="bold red" if severity == "error" else "bold yellow",
            ),
            _text(rule.get("status"), "—"),
            _text(rule.get("description"), "—"),
            _text(rule.get("requirement_ref"), "—"),
        )
    console.print(table)


def render_search_update(console: Console, response: Mapping[str, Any]) -> None:
    """Показать результат обновления поискового индекса.

    :param console: Консоль для вывода.
    :param response: Ответ ``POST /search/update-data``.
    """
    console.rule("Поисковый индекс", style="blue", characters="=")
    console.print(f"Статус: {_text(response.get('status'), '—')}")
    console.print(f"Обновлено: {_text(response.get('updated'), '0')}")
    console.print(f"Сообщение: {_text(response.get('message'), '—')}")


def render_theme_ready(console: Console, payload: Any) -> None:
    """Показать ответ проверки готовности генератора тем.

    :param console: Консоль для вывода.
    :param payload: Произвольный ответ сервиса.
    """
    console.rule("Генератор тем", style="blue", characters="=")
    if isinstance(payload, (dict, list)):
        text = json.dumps(payload, ensure_ascii=False, indent=2)
    else:
        text = str(payload)
    console.print(escape(text))
