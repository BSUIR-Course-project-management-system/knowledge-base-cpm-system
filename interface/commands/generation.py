"""Команды генерации тем проектов."""

from __future__ import annotations

from typing import Any

from interface.client import GatewayClient
from interface.ui import prompts

MIN_LENGTH = 2
MAX_LENGTH = 160


def validate_subject_area(value: str) -> bool | str:
    """Проверить предметную область.

    :param value: Введённое значение.
    :return: ``True`` либо текст ошибки.
    """
    length = len(value.strip())
    if length < MIN_LENGTH:
        return f"Введите не менее {MIN_LENGTH} символов."
    if length > MAX_LENGTH:
        return f"Не больше {MAX_LENGTH} символов."
    return True


def prompt_subject_area() -> str:
    """Запросить предметную область.

    :return: Название предметной области.
    """
    return prompts.text(
        "Введите предметную область (например, «Экология»):",
        validate=validate_subject_area,
    ).strip()


def generate_ideas(client: GatewayClient, subject_area: str) -> dict[str, Any]:
    """Сгенерировать темы проектов.

    :param client: Клиент шлюза.
    :param subject_area: Предметная область.
    :return: Ответ с полем ``ideas``.
    """
    return client.generate_ideas(subject_area)
