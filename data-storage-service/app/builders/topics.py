import logging
from collections.abc import Sequence

from pydantic import ValidationError

from app.builders.common import (
    clean_str,
    find_first,
    normalize,
    season_order,
    to_int,
)
from app.domain.parsed import ParsedSpreadsheet
from app.schemas import Season, TopicOut

logger = logging.getLogger(__name__)


class TopicsBuilder:
    """Собирает уникальные темы из групповых листов и листов тем."""

    def build(self, parsed: Sequence[ParsedSpreadsheet]) -> tuple[TopicOut, ...]:
        """Строит темы снимка.

        Темы из групповых листов считаются использованными. Дубликаты
        объединяются по ``(year, season, normalize(topic))``, пустые поля
        дополняются из другой записи.

        :param parsed: Разобранные таблицы в детерминированном порядке.
        :type parsed: Sequence[ParsedSpreadsheet]
        :return: Темы, отсортированные по году, сезону и нормализованному
            названию.
        :rtype: tuple[TopicOut, ...]
        """
        candidates: dict[
            tuple[int, Season | None, str], list[tuple[bool, dict]]
        ] = {}

        for spreadsheet in parsed:
            for sheet in spreadsheet.sheets:
                if sheet.kind not in ("group", "topics"):
                    continue
                if not isinstance(sheet.records, list):
                    continue

                used = sheet.kind == "group"
                for row in sheet.records:
                    if not isinstance(row, dict):
                        continue
                    topic = clean_str(find_first(row, "topic"))
                    if topic is None:
                        logger.warning(
                            "Запись темы без названия пропущена в таблице %s",
                            spreadsheet.title,
                        )
                        continue
                    key = (
                        spreadsheet.year,
                        spreadsheet.season,
                        normalize(topic),
                    )
                    candidates.setdefault(key, []).append((used, row))

        topics: list[TopicOut] = []
        for (year, season, _), items in candidates.items():
            items.sort(key=lambda item: not item[0])
            topic = _first_clean(items, "topic")
            if topic is None:
                continue

            try:
                topics.append(
                    TopicOut(
                        id="0",
                        year=year,
                        season=season,
                        topic=topic,
                        description=_first_clean(items, "description"),
                        is_used=any(used for used, _ in items),
                        curator=_first_clean(items, "curator"),
                        examiner=_first_clean(items, "examiner"),
                        date_defence=_first_clean(items, "date_defence"),
                        rounded_final_grade=_first_int(items, "rounded_final_grade"),
                        technologies=_first_clean(items, "technologies"),
                    )
                )
            except ValidationError:
                logger.warning(
                    "Запись темы за %s год пропущена из-за некорректных данных",
                    year,
                )

        topics.sort(
            key=lambda item: (
                item.year,
                season_order(item.season),
                normalize(item.topic),
            )
        )
        return tuple(
            topic.model_copy(update={"id": str(index)})
            for index, topic in enumerate(topics, start=1)
        )


def _first_clean(items: list[tuple[bool, dict]], field: str) -> str | None:
    """Возвращает первое непустое текстовое значение поля."""
    for _, row in items:
        value = clean_str(find_first(row, field))
        if value is not None:
            return value
    return None


def _first_int(items: list[tuple[bool, dict]], field: str) -> int | None:
    """Возвращает первое корректное целое значение поля."""
    for _, row in items:
        value = to_int(find_first(row, field))
        if value is not None:
            return value
    return None
