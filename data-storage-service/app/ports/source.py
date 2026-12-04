from typing import Protocol

from app.domain.raw import RawSpreadsheet, SpreadsheetRef


class SpreadsheetSource(Protocol):
    """Источник Google-таблиц.

    Реализации обязаны возвращать данные в одинаковом доменном формате
    независимо от способа получения (Google API или fixture-файл).
    """

    def list_spreadsheets(self) -> list[SpreadsheetRef]:
        """Возвращает список доступных таблиц.

        :return: Ссылки на таблицы.
        :rtype: list[SpreadsheetRef]
        """
        ...

    def fetch(self, ref: SpreadsheetRef) -> RawSpreadsheet:
        """Выгружает все листы указанной таблицы.

        :param ref: Ссылка на таблицу.
        :type ref: SpreadsheetRef
        :return: Сырые данные таблицы с развёрнутыми объединёнными ячейками.
        :rtype: RawSpreadsheet
        """
        ...
