import math
import re
from datetime import date, datetime, time
from typing import Any

from app.schemas import Season

_MISSING = object()

SEASON_ORDER: dict[Season | None, int] = {
    "autumn": 0,
    "spring": 1,
    None: 2,
}


def season_order(season: Season | None) -> int:
    """Возвращает порядок сезона внутри учебного года.

    :param season: Сезон или ``None`` для legacy-данных.
    :type season: Season | None
    :return: ``autumn`` → 0, ``spring`` → 1, ``None`` → 2.
    :rtype: int
    """
    return SEASON_ORDER[season]


def normalize(text: object) -> str:
    """Нормализует текст для сравнения.

    :param text: Исходное значение.
    :return: Строка без пробелов по краям, в нижнем регистре, без ``ё``.
    :rtype: str
    """
    return str(text).strip().lower().replace("ё", "е")


def _find_first(data: Any, key: str) -> object:
    """Рекурсивно ищет ключ и возвращает sentinel, если его нет."""
    if isinstance(data, dict):
        if key in data:
            return data[key]
        for value in data.values():
            found = _find_first(value, key)
            if found is not _MISSING:
                return found
    elif isinstance(data, (list, tuple)):
        for item in data:
            found = _find_first(item, key)
            if found is not _MISSING:
                return found
    return _MISSING


def find_first(data: Any, key: str, default: object = None) -> object:
    """Ищет первое значение ключа в словарях и списках.

    :param data: Данные для поиска.
    :param key: Искомый ключ.
    :type key: str
    :param default: Значение, если ключ не найден.
    :return: Найденное значение или ``default``.
    :rtype: object
    """
    found = _find_first(data, key)
    return default if found is _MISSING else found


def clean_str(value: object) -> str | None:
    """Приводит значение к непустой строке без пробелов по краям.

    Словари и списки считаются отсутствующим значением: для текстовых
    полей они означают незаполненную иерархию.

    :param value: Исходное значение.
    :return: Строка или ``None``.
    :rtype: str | None
    """
    if value is None or isinstance(value, (dict, list, tuple, set)):
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    text = value.strip() if isinstance(value, str) else str(value).strip()
    return text or None


def to_int(value: object) -> int | None:
    """Преобразует значение в целое число без потери дробной части.

    Дробные значения с ненулевой дробной частью не округляются,
    а считаются некорректными и возвращают ``None``.

    :param value: Исходное значение.
    :return: Целое число или ``None``.
    :rtype: int | None
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isfinite(value) and value.is_integer():
            return int(value)
        return None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if re.fullmatch(r"[-+]?\d+", text):
            return int(text)
        try:
            number = float(text.replace(",", "."))
        except ValueError:
            return None
        if math.isfinite(number) and number.is_integer():
            return int(number)
    return None


_MONTH_ALIASES: dict[str, int] = {
    "январь": 1,
    "января": 1,
    "январ": 1,
    "янв": 1,
    "февраль": 2,
    "февраля": 2,
    "феврал": 2,
    "февр": 2,
    "фев": 2,
    "март": 3,
    "марта": 3,
    "мар": 3,
    "апрель": 4,
    "апреля": 4,
    "апрел": 4,
    "апр": 4,
    "май": 5,
    "мая": 5,
    "июнь": 6,
    "июня": 6,
    "июн": 6,
    "июль": 7,
    "июля": 7,
    "июл": 7,
    "август": 8,
    "августа": 8,
    "авг": 8,
    "сентябрь": 9,
    "сентября": 9,
    "сентябр": 9,
    "сент": 9,
    "сен": 9,
    "октябрь": 10,
    "октября": 10,
    "октябр": 10,
    "окт": 10,
    "ноябрь": 11,
    "ноября": 11,
    "ноябр": 11,
    "нояб": 11,
    "ноя": 11,
    "декабрь": 12,
    "декабря": 12,
    "декабр": 12,
    "дек": 12,
}

_NUMERIC_DAY_MONTH = re.compile(
    r"^(?P<day>\d{1,2})\s*[.\-/]\s*(?P<month>\d{1,2})"
    r"(?:\s*[.\-/]\s*(?P<year>\d{2}|\d{4}))?$"
)
_TEXT_DAY_MONTH = re.compile(
    r"^(?P<day>\d{1,2})\s*[.\-/]?\s*(?P<month>[а-я]+)\.?"
    r"(?:\s*(?P<year>\d{2}|\d{4}))?$"
)


def parse_day(value: object, default_year: int) -> date | None:
    """Разбирает день и месяц из значения ячейки.

    Поддерживаются числовые формы ``28.09``, ``28-09``, ``28/09``,
    ``28.09.2025``, ``28.09.25`` и текстовые ``28 сентября``, ``8окт``,
    ``8 окт.``, ``8 октября 2025``.

    Если год указан в значении, используется он; двузначный год
    раскрывается по правилу ``strptime('%y')``: ``00–68`` → ``2000–2068``,
    ``69–99`` → ``1969–1999``. Без года используется ``default_year``.
    Если в ячейке указан диапазон, берётся только первая дата.

    :param value: Значение ячейки.
    :param default_year: Год для формата без года.
    :type default_year: int
    :return: Дата или ``None``, если разобрать не удалось.
    :rtype: date | None
    """
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        return None

    text = value.strip().lower().replace("ё", "е").replace("\xa0", " ")
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"^с\s+", "", text)
    if not text:
        return None

    parsed = _parse_single_day(text, default_year)
    if parsed is not None:
        return parsed

    first_part = _first_range_part(text)
    if first_part == text:
        return None
    return _parse_single_day(first_part, default_year)


def _parse_single_day(text: str, default_year: int) -> date | None:
    """Разбирает одну дату с учётом указанного года."""
    numeric = _NUMERIC_DAY_MONTH.fullmatch(text)
    if numeric is not None:
        day = int(numeric.group("day"))
        month = int(numeric.group("month"))
        year = _resolve_year(numeric.group("year"), default_year)
        return _safe_date(year, month, day)

    textual = _TEXT_DAY_MONTH.fullmatch(text)
    if textual is None:
        return None

    day = int(textual.group("day"))
    month = _MONTH_ALIASES.get(textual.group("month"))
    if month is None:
        return None
    year = _resolve_year(textual.group("year"), default_year)
    return _safe_date(year, month, day)


def _resolve_year(raw_year: str | None, default_year: int) -> int:
    """Раскрывает двузначный год или использует год по умолчанию."""
    if raw_year is None:
        return default_year
    year = int(raw_year)
    if len(raw_year) == 2:
        return 2000 + year if year <= 68 else 1900 + year
    return year



def _safe_date(year: int, month: int, day: int) -> date | None:
    """Создаёт дату, возвращая ``None`` для некорректных значений."""
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _first_range_part(text: str) -> str:
    """Возвращает первую часть диапазона дат."""
    for separator in ("—", "–"):
        if separator in text:
            return text.split(separator, 1)[0].strip()

    parts = re.split(r"\s+по\s+", text, maxsplit=1)
    if len(parts) == 2:
        return parts[0].strip()

    if "-" in text:
        return text.split("-", 1)[0].strip()

    return text



def parse_clock(value: object) -> time | None:
    """Разбирает время в формате ``HH:MM``.

    :param value: Значение ячейки.
    :return: Время или ``None``, если разобрать не удалось.
    :rtype: time | None
    """
    if isinstance(value, datetime):
        return value.time().replace(second=0, microsecond=0)
    if isinstance(value, time):
        return value
    if not isinstance(value, str):
        return None

    match = re.fullmatch(r"(\d{1,2})[.:](\d{2})", value.strip())
    if match is None:
        return None

    hours = int(match.group(1))
    minutes = int(match.group(2))
    if not (0 <= hours <= 23 and 0 <= minutes <= 59):
        return None
    return time(hours, minutes)
