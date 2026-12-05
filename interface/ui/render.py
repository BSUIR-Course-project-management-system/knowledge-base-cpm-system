"""Отрисовка данных в консоли: темы, поиск, профиль."""

from __future__ import annotations

from typing import Any, Mapping

from rich.console import Console
from rich.markup import escape
from rich.table import Table

from interface.ui import console as ui_console

ROLE_LABELS = {
    "student": "Студент",
    "teacher": "Преподаватель",
    "admin": "Администратор",
}


def _text(value: Any, default: str = "Не указано") -> str:
    """Привести значение к безопасной для разметки строке.

    :param value: Исходное значение.
    :param default: Текст для пустого значения.
    :return: Экранированная строка.
    """
    if value is None or value == "":
        return default
    return escape(str(value))


def _used_text(value: Any) -> str:
    """Показать признак занятости темы.

    :param value: Значение ``is_used`` из ответа сервиса.
    :return: «Да», «Нет» или «Не указано».
    """
    if value is None or value == "":
        return "Не указано"
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "1", "да", "yes"}:
            return "Да"
        if normalized in {"false", "0", "нет", "no"}:
            return "Нет"
    return "Да" if value else "Нет"


def _print_topic(
    console: Console,
    topic: Mapping[str, Any],
    *,
    fallback_name: str | None = None,
) -> None:
    """Напечатать карточку темы.

    :param console: Консоль для вывода.
    :param topic: Поля темы.
    :param fallback_name: Название, если в данных его нет.
    """
    name = topic.get("topic") or topic.get("title") or fallback_name
    used_text = _used_text(topic.get("is_used"))

    console.print(f"ID: {_text(topic.get('id') or topic.get('original_id'))}")
    console.print(f"Название: {_text(name, 'Неизвестная тема')}")
    console.print(f"Описание: {_text(topic.get('description'), 'Нет описания')}")
    console.print(f"Занята: {used_text}")
    console.print(f"Куратор: {_text(topic.get('curator'), 'Не указан')}")
    console.print(f"Проверяющий: {_text(topic.get('examiner'), 'Не указан')}")
    console.print(f"Дата: {_text(topic.get('date_defence'), '??.??.????')}")
    grade = topic.get("rounded_final_grade")
    console.print(f"Оценка: {_text(grade, 'Нет оценки')}")

    if topic.get("year") is not None:
        console.print(f"Год: {_text(topic.get('year'))}")
    technologies = topic.get("technologies")
    if technologies:
        if isinstance(technologies, (list, tuple)):
            technologies = ", ".join(str(item) for item in technologies)
        console.print(f"Технологии: {_text(technologies)}")


def render_topics(
    console: Console,
    page: Mapping[str, Any],
    *,
    offset: int = 0,
) -> None:
    """Показать страницу тем в виде карточек.

    :param console: Консоль для вывода.
    :param page: Страница с полями ``total`` и ``items``.
    :param offset: Смещение страницы.
    """
    items = list(page.get("items") or [])
    total = int(page.get("total") or len(items))

    console.rule("Темы", style="blue", characters="=")
    if not items:
        message = "Больше тем нет." if offset else "Темы не найдены."
        console.print(f"[{ui_console.WARNING}]{message}[/]")
        return

    for index, topic in enumerate(items, start=offset + 1):
        console.rule(f"Тема № {index}", style="blue")
        _print_topic(console, topic)

    end = offset + len(items)
    console.print(f"\n[bold cyan]Показано {offset + 1}–{end} из {total}.[/]")


def render_search_results(console: Console, response: Mapping[str, Any]) -> None:
    """Показать результаты подбора тем.

    :param console: Консоль для вывода.
    :param response: Ответ поиска с полем ``results``.
    """
    results = list(response.get("results") or [])
    if not results:
        console.print(
            f"[{ui_console.WARNING}]Ничего не найдено. "
            "Попробуйте изменить параметры поиска.[/]"
        )
        return

    console.print("\n[bold magenta] Подробные описания найденных тем:[/]")
    for index, item in enumerate(results, start=1):
        metadata = item.get("metadata") or {}
        document = item.get("document")
        console.rule(f"[bold cyan]Тема {index}[/]")
        _print_topic(console, metadata, fallback_name=document)
        distance = item.get("distance")
        if isinstance(distance, (int, float)):
            console.print(f"Расстояние: {distance:.4f}")


def render_papers(console: Console, response: Mapping[str, Any]) -> None:
    """Показать найденные научные публикации.

    :param console: Консоль для вывода.
    :param response: Ответ поиска литературы.
    """
    results = list(response.get("results") or [])
    if not results:
        console.print(f"[{ui_console.WARNING}]Публикации не найдены.[/]")
        return

    table = Table(
        title=f"Публикации по запросу: {escape(str(response.get('query', '')))}",
        header_style="bold cyan",
        border_style="blue",
        show_lines=True,
    )
    table.add_column("№", justify="right", width=3)
    table.add_column("Название", overflow="fold")
    table.add_column("Авторы", overflow="fold")
    table.add_column("Год", justify="right", width=6)
    table.add_column("Источник", overflow="fold")
    table.add_column("Ссылка", overflow="fold")
    table.add_column("Релевантность", justify="right", width=13)

    for index, paper in enumerate(results, start=1):
        link = paper.get("doi") or paper.get("url") or ""
        relevance = paper.get("relevance")
        table.add_row(
            str(index),
            _text(paper.get("title"), "Без названия"),
            _text(paper.get("authors"), "Не указаны"),
            _text(paper.get("year"), "—"),
            _text(paper.get("venue") or paper.get("source"), "—"),
            _text(link, "—"),
            f"{relevance:.3f}" if isinstance(relevance, (int, float)) else "—",
        )

    console.print(table)


def render_profile(console: Console, info: Mapping[str, Any]) -> None:
    """Показать профиль текущего пользователя.

    :param console: Консоль для вывода.
    :param info: Результат :func:`interface.commands.auth.whoami`.
    """
    role = str(info.get("role") or "")
    profile = info.get("profile") or {}

    console.rule("Профиль", style="blue", characters="=")
    console.print(f"Роль: [bold cyan]{ROLE_LABELS.get(role, role or 'неизвестно')}[/]")
    console.print(f"ID: {_text(info.get('user_id'))}")

    if not profile:
        console.print("Профиль для этой роли не предусмотрен.")
        return

    full_name = " ".join(
        part
        for part in (
            profile.get("surname"),
            profile.get("first_name"),
            profile.get("middle_name"),
        )
        if part
    )
    console.print(f"ФИО: {_text(full_name)}")

    group = profile.get("group")
    if group:
        console.print(f"Группа: {_text(group)}")

    technologies = profile.get("technologies") or []
    if technologies:
        console.print(f"Технологии: {_text(', '.join(map(str, technologies)))}")
