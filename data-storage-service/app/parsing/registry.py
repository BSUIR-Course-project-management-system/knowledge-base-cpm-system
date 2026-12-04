import logging
import re
from collections.abc import Sequence

from app.core.exceptions import ParseError
from app.domain.parsed import ParsedSheet, ParsedSpreadsheet, Season
from app.domain.raw import RawSpreadsheet
from app.parsing.headers import normalize
from app.ports.parsing import SheetParser

logger = logging.getLogger(__name__)

YEAR_PATTERN = re.compile(r"\d{4}")
SPRING_MARKER = "весна"
AUTUMN_MARKER = "осень"


class ParserRegistry:
    """Реестр парсеров листов.

    :param parsers: Парсеры в порядке приоритета.
    :type parsers: Sequence[SheetParser]
    """

    def __init__(self, parsers: Sequence[SheetParser]) -> None:
        self._parsers = list(parsers)

    def resolve(self, sheet_title: str) -> SheetParser | None:
        """Возвращает первый парсер, поддерживающий лист.

        :param sheet_title: Название листа.
        :type sheet_title: str
        :return: Подходящий парсер или ``None``.
        :rtype: SheetParser | None
        """
        for parser in self._parsers:
            if parser.supports(sheet_title):
                return parser
        return None


class SpreadsheetParser:
    """Разбирает все листы одной Google-таблицы.

    :param registry: Реестр парсеров листов.
    :type registry: ParserRegistry
    """

    def __init__(self, registry: ParserRegistry) -> None:
        self._registry = registry

    def parse(self, raw: RawSpreadsheet) -> ParsedSpreadsheet | None:
        """Разбирает таблицу и изолирует ошибки отдельных листов.

        :param raw: Сырые данные таблицы.
        :type raw: RawSpreadsheet
        :return: Разобранная таблица или ``None``, если в названии нет года
            либо указаны оба сезона одновременно.
        :rtype: ParsedSpreadsheet | None
        """
        year_match = YEAR_PATTERN.search(raw.ref.title)
        if year_match is None:
            logger.warning(
                "Таблица без года пропущена: %s (%s)", raw.ref.title, raw.ref.id
            )
            return None

        normalized_title = normalize(raw.ref.title)
        is_spring = SPRING_MARKER in normalized_title
        is_autumn = AUTUMN_MARKER in normalized_title
        if is_spring and is_autumn:
            logger.warning(
                "Таблица с неоднозначным сезоном пропущена: %s (%s)",
                raw.ref.title,
                raw.ref.id,
            )
            return None

        season: Season | None
        if is_spring:
            season = "spring"
        elif is_autumn:
            season = "autumn"
        else:
            season = None

        year = int(year_match.group())
        parsed_sheets: list[ParsedSheet] = []

        for sheet_title, rows in raw.sheets.items():
            parser = self._registry.resolve(sheet_title)
            if parser is None:
                logger.info("Неизвестный тип листа пропущен: %s", sheet_title)
                continue

            try:
                parsed_sheets.append(parser.parse(sheet_title, rows))
            except (
                ParseError,
                KeyError,
                IndexError,
                ValueError,
                TypeError,
                AttributeError,
            ):
                logger.exception(
                    "Не удалось разобрать лист %s таблицы %s",
                    sheet_title,
                    raw.ref.id,
                )

        return ParsedSpreadsheet(
            year=year,
            title=raw.ref.title,
            sheets=parsed_sheets,
            season=season,
        )
