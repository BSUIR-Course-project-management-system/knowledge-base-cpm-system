"""Команды поиска: рекомендации, интересы и литература."""

from __future__ import annotations

from typing import Any, Sequence

from interface.client import GatewayClient
from interface.ui import prompts

RECOMMEND_RESULTS = 4
INTERESTS_RESULTS = 10
DOCUMENTS_RESULTS = 10


def validate_query(value: str) -> bool | str:
    """Проверить, что поисковый запрос не пустой.

    :param value: Введённое значение.
    :return: ``True`` либо текст ошибки.
    """
    if value.strip():
        return True
    return "Запрос не может быть пустым."


def is_used_filter(choices: Sequence[str]) -> bool | None:
    """Определить фильтр занятости по выбранным вариантам.

    :param choices: Выбранные варианты «Занятые» и «Свободные».
    :return: ``True``, ``False`` или ``None`` для всех тем.
    """
    used = "Занятые" in choices
    free = "Свободные" in choices
    if used and free:
        return None
    if used:
        return True
    if free:
        return False
    return None


def prompt_recommend(client: GatewayClient) -> dict[str, Any]:
    """Запросить параметры и подобрать темы по текстовому запросу.

    :param client: Клиент шлюза.
    :return: Ответ с полем ``results``.
    """
    query = prompts.text("Введите запрос для поиска:", validate=validate_query).strip()
    occupation = prompts.checkbox(
        "Выберите тип тем по занятости:",
        ["Занятые", "Свободные"],
    )
    examiner = prompts.text("Имя проверяющего (Enter, если не важно):").strip() or None

    return client.search_topic(
        query=query,
        n_results=RECOMMEND_RESULTS,
        is_used=is_used_filter(occupation),
        examiner=examiner,
    )


def prompt_interests(client: GatewayClient) -> dict[str, Any]:
    """Подобрать темы по технологиям из профиля студента.

    :param client: Клиент шлюза.
    :return: Ответ с полем ``results``.
    """
    return client.search_interests(n_results=INTERESTS_RESULTS)


def prompt_documents(client: GatewayClient) -> dict[str, Any]:
    """Запросить тему и найти научные публикации.

    :param client: Клиент шлюза.
    :return: Ответ с полем ``results``.
    """
    query = prompts.text(
        "Введите тему для поиска литературы:", validate=validate_query
    ).strip()
    return client.search_documents(query, limit=DOCUMENTS_RESULTS)
