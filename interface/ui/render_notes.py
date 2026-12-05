"""Отрисовка расписания, идей, файлов и замечаний."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any, Mapping

from rich.console import Console
from rich.markup import escape
from rich.table import Table
from rich.text import Text

from interface.ui import console as ui_console
from interface.ui.render import _text


def _parse_datetime(value: Any) -> datetime | None:
    """Разобрать дату-время из ответа сервиса.

    :param value: Строка ISO 8601.
    :return: ``datetime`` либо ``None``.
    """
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def render_schedule(
    console: Console,
    response: Mapping[str, Any],
    payload: Mapping[str, Any],
) -> None:
    """Показать сгенерированное расписание опроцентовок.

    :param console: Консоль для вывода.
    :param response: Ответ с полем ``schedule``.
    :param payload: Параметры запроса (проверяющий, год, длительность).
    """
    dates = list(response.get("schedule") or [])
    duration = int(payload.get("duration_minutes") or 0)

    console.rule("Результат", characters="=", style="blue")
    console.print(f"Проверяющий: {_text(payload.get('examiner'))}")
    console.print(f"Год: {_text(payload.get('year'))}")

    if not dates:
        console.print(f"[{ui_console.WARNING}]Не удалось найти свободные интервалы.[/]")
        return

    for index, raw in enumerate(dates, start=1):
        start = _parse_datetime(raw)
        if start is None:
            console.print(f"  Опроцентовка {index}: {_text(raw)}")
            continue
        end = start + timedelta(minutes=duration)
        console.print(
            f"  Опроцентовка {index}: "
            f"{start.strftime('%Y-%m-%d %H:%M')} – {end.strftime('%H:%M')}"
        )


def render_ideas(console: Console, response: Mapping[str, Any]) -> None:
    """Показать сгенерированные идеи проектов.

    :param console: Консоль для вывода.
    :param response: Ответ с полем ``ideas``.
    """
    ideas = list(response.get("ideas") or [])

    console.rule("Идеи проектов", style="blue", characters="=")
    console.print(f"Предметная область: {_text(response.get('subject_area'))}")

    if not ideas:
        console.print(f"[{ui_console.WARNING}]Идеи не сгенерированы.[/]")
        return

    for index, idea in enumerate(ideas, start=1):
        console.rule(f"Идея № {index}", style="blue")
        console.print(f"Название: {_text(idea.get('title'), 'Без названия')}")
        console.print(f"Описание: {_text(idea.get('description'), 'Нет описания')}")
        console.print(f"Цель: {_text(idea.get('goal'), 'Не указана')}")
        functionality = list(idea.get("recommended_functionality") or [])
        if functionality:
            console.print("Рекомендуемые функции:")
            for item in functionality:
                console.print(f"  • {_text(item)}")


def _human_size(size: Any) -> str:
    """Показать размер файла в удобном виде.

    :param size: Размер в байтах.
    :return: Строка с размером.
    """
    try:
        value = int(size)
    except (TypeError, ValueError):
        return "—"
    if value < 1024:
        return f"{value} Б"
    if value < 1024 * 1024:
        return f"{value / 1024:.1f} КБ"
    return f"{value / (1024 * 1024):.1f} МБ"


def render_files(console: Console, response: Mapping[str, Any]) -> None:
    """Показать список файлов листа задания.

    :param console: Консоль для вывода.
    :param response: Ответ с полем ``files``.
    """
    files = list(response.get("files") or [])

    console.rule("Файлы листа задания", style="blue", characters="=")
    if not files:
        console.print(f"[{ui_console.WARNING}]Файлы ещё не сгенерированы.[/]")
        return

    table = Table(
        header_style="bold cyan",
        border_style="blue",
        show_lines=True,
    )
    table.add_column("№", justify="right", width=3)
    table.add_column("Имя файла", overflow="fold")
    table.add_column("Размер", justify="right", width=10)
    table.add_column("Ссылка", overflow="fold")

    for index, item in enumerate(files, start=1):
        table.add_row(
            str(index),
            _text(item.get("name"), "—"),
            _human_size(item.get("size")),
            _text(item.get("url"), "—"),
        )
    console.print(table)

    revision = response.get("system_revision")
    if revision is not None:
        console.print(f"Версия системных данных: {_text(revision)}")


CATEGORY_LABELS = {
    "bibliography": "Библиография",
    "structure": "Структура",
    "spelling": "Орфография",
}


def _format_location(location: Any) -> str:
    """Собрать читаемое место замечания.

    :param location: Словарь ``Location`` из ответа.
    :return: Описание места.
    """
    if not isinstance(location, Mapping):
        return "—"

    parts: list[str] = []
    for key, label in (
        ("page", "стр."),
        ("section", "раздел"),
        ("element", "элемент"),
        ("file", "файл"),
        ("line", "строка"),
    ):
        value = location.get(key)
        if value not in (None, ""):
            parts.append(f"{label} {value}")
    return ", ".join(parts) if parts else "—"


def render_findings(console: Console, response: Mapping[str, Any]) -> None:
    """Показать замечания проверки записки по категориям.

    :param console: Консоль для вывода.
    :param response: Ответ ``POST /notes/check``.
    """
    findings = list(response.get("findings") or [])
    document = response.get("document") or {}

    console.rule("Проверка пояснительной записки", style="blue", characters="=")
    files = document.get("files") or []
    if files:
        console.print(f"Файлы: {_text(', '.join(map(str, files)))}")
    if document.get("pages") is not None:
        console.print(f"Страниц: {_text(document.get('pages'))}")
    console.print(f"Версия правил: {_text(response.get('rule_set_version'))}")

    if not findings:
        console.print(f"[{ui_console.SUCCESS}]Замечаний не найдено.[/]")
        return

    grouped: dict[str, list[Mapping[str, Any]]] = {}
    for finding in findings:
        category = str(finding.get("category") or "other")
        grouped.setdefault(category, []).append(finding)

    for category, items in grouped.items():
        console.rule(CATEGORY_LABELS.get(category, category), style="blue")
        table = Table(
            header_style="bold cyan",
            border_style="blue",
            show_lines=True,
        )
        table.add_column("Уровень", width=10)
        table.add_column("Правило", width=18, overflow="fold")
        table.add_column("Место", width=18, overflow="fold")
        table.add_column("Замечание", overflow="fold")
        table.add_column("Рекомендация", overflow="fold")

        for finding in items:
            severity = str(finding.get("severity") or "")
            severity_text = Text(
                severity,
                style="bold red" if severity == "error" else "bold yellow",
            )
            suggestion = str(finding.get("suggestion") or "")
            if finding.get("needs_manual_review"):
                suggestion = (
                    f"{suggestion} (нужна ручная проверка)"
                    if suggestion
                    else "Нужна ручная проверка"
                )
            table.add_row(
                severity_text,
                _text(finding.get("rule_id"), "—"),
                _text(_format_location(finding.get("location")), "—"),
                _text(finding.get("message"), "—"),
                _text(suggestion, "—"),
            )
        console.print(table)

    stats = response.get("stats")
    if stats:
        console.print(f"Статистика: {escape(json.dumps(stats, ensure_ascii=False))}")
