import logging
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

from pydantic import ValidationError

from app.builders.common import (
    clean_str,
    find_first,
    normalize,
    parse_clock,
    parse_day,
    season_order,
)
from app.domain.parsed import ParsedSpreadsheet
from app.schemas import MilestoneOut, MilestoneScheduleOut, Season

logger = logging.getLogger(__name__)

MILESTONE_KEY_PATTERN = re.compile(r"milestone_(\d+)")
MILESTONE_KEYS = ("milestone_1", "milestone_2", "milestone_3")
MIN_YEAR = 1990
MAX_YEAR = 3000


@dataclass(frozen=True)
class _Candidate:
    """Кандидат в расписание до присвоения идентификатора."""

    year: int
    season: Season | None
    milestone_key: str
    model: MilestoneOut


class MilestonesBuilder:
    """Собирает расписание опроцентовок по годам и сезонам."""

    def build(
        self, parsed: Sequence[ParsedSpreadsheet]
    ) -> dict[int, dict[Season | None, MilestoneScheduleOut]]:
        """Строит расписание снимка.

        :param parsed: Разобранные таблицы в детерминированном порядке.
        :type parsed: Sequence[ParsedSpreadsheet]
        :return: Расписание ``{year: {season: schedule}}``. Каждое расписание
            всегда содержит три ключа ``milestone_N``.
        :rtype: dict[int, dict[Season | None, MilestoneScheduleOut]]
        """
        candidates: list[_Candidate] = []
        periods: set[tuple[int, Season | None]] = set()

        for spreadsheet in parsed:
            for sheet in spreadsheet.sheets:
                if sheet.kind != "milestones":
                    continue
                if not MIN_YEAR <= spreadsheet.year <= MAX_YEAR:
                    logger.warning(
                        "Расписание за %s год пропущено: год вне поддерживаемого диапазона",
                        spreadsheet.year,
                    )
                    continue

                period = (spreadsheet.year, spreadsheet.season)
                periods.add(period)
                if not isinstance(sheet.records, dict):
                    continue

                for milestone_key, rows in sheet.records.items():
                    number = _milestone_number(milestone_key)
                    if number is None or not 1 <= number <= 3:
                        logger.warning(
                            "Подтаблица %s пропущена: ожидается milestone_1..3",
                            milestone_key,
                        )
                        continue
                    if not isinstance(rows, list):
                        continue
                    for row in rows:
                        candidate = self._build_candidate(
                            spreadsheet.year,
                            spreadsheet.season,
                            milestone_key,
                            row,
                        )
                        if candidate is not None:
                            candidates.append(candidate)

        candidates.sort(key=_sort_key)
        grouped: dict[
            int, dict[Season | None, dict[str, list[MilestoneOut]]]
        ] = {}
        for year, season in periods:
            grouped.setdefault(year, {})[season] = {
                key: [] for key in MILESTONE_KEYS
            }

        for index, candidate in enumerate(candidates, start=1):
            model = candidate.model.model_copy(update={"id": str(index)})
            grouped[candidate.year][candidate.season][
                candidate.milestone_key
            ].append(model)

        result: dict[int, dict[Season | None, MilestoneScheduleOut]] = {}
        for year in sorted(grouped):
            schedules: dict[Season | None, MilestoneScheduleOut] = {}
            for season in sorted(grouped[year], key=season_order):
                schedules[season] = MilestoneScheduleOut(
                    year=year,
                    season=season,
                    milestones=grouped[year][season],
                )
            result[year] = schedules
        return result

    def _build_candidate(
        self,
        year: int,
        season: Season | None,
        milestone_key: str,
        row: object,
    ) -> _Candidate | None:
        """Строит одну запись расписания.

        :param year: Год таблицы.
        :type year: int
        :param season: Сезон таблицы.
        :type season: Season | None
        :param milestone_key: Ключ подтаблицы ``milestone_N``.
        :type milestone_key: str
        :param row: Запись подтаблицы.
        :return: Кандидат или ``None``, если запись некорректна.
        :rtype: _Candidate | None
        """
        if not isinstance(row, dict):
            return None

        examiner = clean_str(find_first(row, "examiner"))
        topic_title = clean_str(find_first(row, "topic"))
        if examiner is None or topic_title is None:
            logger.warning(
                "Запись расписания без проверяющего или темы пропущена"
            )
            return None

        day = parse_day(find_first(row, "day"), year)
        start_text, end_text = _time_range(find_first(row, "time"))
        start = parse_clock(start_text)
        end = parse_clock(end_text)
        if day is None or start is None or end is None:
            logger.warning(
                "Запись расписания с неразбираемой датой или временем пропущена"
            )
            return None

        try:
            model = MilestoneOut(
                id="0",
                examiner=examiner,
                topic_title=topic_title,
                start=datetime.combine(day, start),
                end=datetime.combine(day, end),
                hold_format=clean_str(find_first(row, "format")) or "",
                note=clean_str(find_first(row, "note")),
            )
        except ValidationError:
            logger.warning(
                "Запись расписания пропущена из-за некорректных данных"
            )
            return None

        return _Candidate(
            year=year,
            season=season,
            milestone_key=milestone_key,
            model=model,
        )


def _milestone_number(milestone_key: str) -> int | None:
    """Возвращает номер подтаблицы или ``None`` для неизвестного ключа."""
    match = MILESTONE_KEY_PATTERN.fullmatch(milestone_key)
    return int(match.group(1)) if match is not None else None


def _time_range(value: object) -> tuple[object, object]:
    """Извлекает начало и конец времени из разобранного значения."""
    if isinstance(value, Mapping):
        return value.get("start"), value.get("end")
    if isinstance(value, str):
        parts = re.split(r"[-—–]", value, maxsplit=1)
        if len(parts) == 2:
            return parts[0].strip(), parts[1].strip()
    return None, None


def _sort_key(candidate: _Candidate) -> tuple:
    """Детерминированный ключ сортировки расписания."""
    model = candidate.model
    return (
        candidate.year,
        season_order(candidate.season),
        candidate.milestone_key,
        model.start,
        normalize(model.examiner),
        normalize(model.topic_title),
        model.end,
        normalize(model.hold_format),
        normalize(model.note or ""),
    )
