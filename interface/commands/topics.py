"""Команды работы с темами."""

from __future__ import annotations

from typing import Any

from interface.client import GatewayClient
from interface.ui import prompts

PAGE_SIZE = 20

SORT_OPTIONS: dict[str, str | None] = {
    "По баллу": "grade",
    "По году": "year",
    "Нет сортировки": None,
}

USED_OPTIONS: dict[str, bool | None] = {
    "Все темы": None,
    "Свободные": False,
    "Занятые": True,
}


def prompt_filters() -> dict[str, Any]:
    """Запросить сортировку и фильтр занятости.

    :return: Параметры для ``GET /storage/topics``.
    """
    sort_choice = prompts.select("Выберите тип сортировки тем:", list(SORT_OPTIONS))
    used_choice = prompts.select("Фильтр по занятости:", list(USED_OPTIONS))
    return {
        "sort_by": SORT_OPTIONS[sort_choice],
        "is_used": USED_OPTIONS[used_choice],
    }


def fetch_topics(
    client: GatewayClient,
    filters: dict[str, Any],
    *,
    offset: int = 0,
    limit: int = PAGE_SIZE,
) -> dict[str, Any]:
    """Получить страницу тем.

    :param client: Клиент шлюза.
    :param filters: Параметры фильтрации из :func:`prompt_filters`.
    :param offset: Смещение страницы.
    :param limit: Размер страницы.
    :return: Страница с полями ``total`` и ``items``.
    """
    return client.get_topics(**filters, limit=limit, offset=offset)
