"""Команды генерации расписания опроцентовок."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from interface.client import GatewayClient
from interface.ui import prompts

DATE_FORMAT = "%Y-%m-%d"
MIN_DURATION = 1
MAX_DURATION = 120
MIN_YEAR = 1990
MAX_YEAR = 3000


def validate_date(value: str) -> bool | str:
    """Проверить формат даты ``YYYY-MM-DD``.

    :param value: Введённое значение.
    :return: ``True`` либо текст ошибки.
    """
    try:
        datetime.strptime(value.strip(), DATE_FORMAT)
    except ValueError:
        return "Неверный формат даты. Ожидается YYYY-MM-DD."
    return True


def validate_duration(value: str) -> bool | str:
    """Проверить длительность опроцентовки.

    :param value: Введённое значение.
    :return: ``True`` либо текст ошибки.
    """
    if not value.strip().isdigit():
        return f"Введите число от {MIN_DURATION} до {MAX_DURATION}."
    duration = int(value)
    if duration < MIN_DURATION or duration > MAX_DURATION:
        return (
            f"Продолжительность должна быть от {MIN_DURATION} до {MAX_DURATION} минут."
        )
    return True


def validate_year(value: str) -> bool | str:
    """Проверить год.

    :param value: Введённое значение.
    :return: ``True`` либо текст ошибки.
    """
    if not value.strip().isdigit():
        return "Введите год числом."
    year = int(value)
    if year < MIN_YEAR or year > MAX_YEAR:
        return f"Год должен быть от {MIN_YEAR} до {MAX_YEAR}."
    return True


def prompt_schedule() -> dict[str, Any]:
    """Запросить данные для генерации расписания.

    :return: Тело запроса ``POST /schedule/milestones``.
    :raises ValueError: Если конечная дата не позже начальной.
    """
    examiner = prompts.text(
        "Фамилия и инициалы проверяющего:", validate=_validate_required
    ).strip()
    year_text = prompts.text(
        "Год:",
        default=str(datetime.now().year),
        validate=validate_year,
    ).strip()
    start_text = prompts.text(
        "Дата принятия темы (YYYY-MM-DD):", validate=validate_date
    ).strip()
    end_text = prompts.text(
        "Конечная дата (защита) (YYYY-MM-DD):", validate=validate_date
    ).strip()
    duration_text = prompts.text(
        "Продолжительность опроцентовки (1–120 минут):",
        default="30",
        validate=validate_duration,
    ).strip()

    start = datetime.strptime(start_text, DATE_FORMAT)
    end = datetime.strptime(end_text, DATE_FORMAT)
    if end <= start:
        raise ValueError("Конечная дата должна быть позже начальной.")

    # Сервис сам раскладывает рабочие часы; клиент передаёт границы дней.
    start_date = start.replace(hour=0, minute=0, second=0)
    end_date = end.replace(hour=23, minute=59, second=59)

    return {
        "examiner": examiner,
        "year": int(year_text),
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "duration_minutes": int(duration_text),
    }


def generate_schedule(client: GatewayClient, payload: dict[str, Any]) -> dict[str, Any]:
    """Сгенерировать расписание.

    :param client: Клиент шлюза.
    :param payload: Тело запроса.
    :return: Ответ с полем ``schedule``.
    """
    return client.generate_schedule(payload)


def _validate_required(value: str) -> bool | str:
    """Проверить обязательное поле.

    :param value: Введённое значение.
    :return: ``True`` либо текст ошибки.
    """
    if value.strip():
        return True
    return "Значение не может быть пустым."
