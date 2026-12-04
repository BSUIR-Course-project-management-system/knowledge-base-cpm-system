from collections.abc import Sequence
from typing import Protocol, TypeVar

from app.domain.parsed import ParsedSheet, ParsedSpreadsheet


class SheetParser(Protocol):
    """Парсер одного листа Google-таблицы."""

    def supports(self, sheet_title: str) -> bool:
        """Проверяет, подходит ли парсер для указанного листа.

        :param sheet_title: Название листа.
        :type sheet_title: str
        :return: ``True``, если парсер умеет разбирать такой лист.
        :rtype: bool
        """
        ...

    def parse(self, sheet_title: str, raw: list[list]) -> ParsedSheet:
        """Разбирает строки листа.

        :param sheet_title: Название листа; используется для ``ParsedSheet.title``
            и для определения ``group_id``.
        :type sheet_title: str
        :param raw: Строки листа с развёрнутыми объединёнными ячейками.
        :type raw: list[list]
        :return: Разобранный лист.
        :rtype: ParsedSheet
        :raises ParseError: если структура листа не соответствует ожидаемой.
        """
        ...


T = TypeVar("T", covariant=True)


class SnapshotBuilder(Protocol[T]):
    """Строит часть снимка из разобранных таблиц."""

    def build(self, parsed: Sequence[ParsedSpreadsheet]) -> T:
        """Формирует результат из разобранных таблиц.

        :param parsed: Разобранные таблицы в детерминированном порядке.
        :type parsed: Sequence[ParsedSpreadsheet]
        :return: Построенная сущность снимка.
        :rtype: T
        """
        ...
