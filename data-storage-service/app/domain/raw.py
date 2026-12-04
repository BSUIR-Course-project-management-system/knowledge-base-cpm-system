from dataclasses import dataclass


@dataclass(frozen=True)
class SpreadsheetRef:
    """Ссылка на Google-таблицу.

    :param id: Идентификатор таблицы в Google Drive.
    :param title: Название таблицы.
    :param modified_time: Время последнего изменения в формате Google Drive.
    """

    id: str
    title: str
    modified_time: str | None = None


@dataclass
class RawSpreadsheet:
    """Сырые данные таблицы до разбора.

    Объединённые ячейки в ``sheets`` уже развёрнуты, поэтому значение
    каждой ячейки доступно без дополнительного обращения к Google API.

    :param ref: Ссылка на исходную таблицу.
    :param sheets: Значения листов в формате ``{название_листа: строки}``.
    """

    ref: SpreadsheetRef
    sheets: dict[str, list[list]]
