import logging
import re

import pandas as pd

from app.domain.parsed import ParsedSheet
from app.parsing.columns import ColumnMapper
from app.parsing.headers import (
    HIERARCHY_DIVIDE_SYMBOL,
    HeaderBuilder,
    normalize,
)
from app.parsing.values import ValueConverter

logger = logging.getLogger(__name__)

GROUP_TITLE_LENGTH = 6
TOPICS_SHEET_MARKER = "темы"
MILESTONE_SHEET_MARKER = "график опроцентов"
MILESTONE_SEPARATOR = "опроцентов"
MILESTONE_PREFIX = "milestone_"


def build_dataframe(
    raw: list[list],
    header_builder: HeaderBuilder,
    column_mapper: ColumnMapper,
) -> pd.DataFrame:
    """Строит DataFrame с каноническими именами столбцов.

    :param raw: Строки листа.
    :type raw: list[list]
    :param header_builder: Построитель заголовков.
    :type header_builder: HeaderBuilder
    :param column_mapper: Маппер столбцов.
    :type column_mapper: ColumnMapper
    :return: Таблица с данными и каноническими заголовками.
    :rtype: pandas.DataFrame
    """
    padded = header_builder.pad(raw)
    header_rows = header_builder.header_height(raw)
    keys = header_builder.build(padded[:header_rows])
    columns = [column_mapper.map(key) for key in keys]
    return pd.DataFrame(padded[header_rows:], columns=columns)


def row_to_nested_dicts(
    row: pd.Series,
    value_converter: ValueConverter,
    divide_symbol: str = HIERARCHY_DIVIDE_SYMBOL,
) -> dict:
    """Преобразует строку таблицы во вложенный словарь.

    :param row: Строка DataFrame.
    :type row: pandas.Series
    :param value_converter: Преобразователь значений.
    :type value_converter: ValueConverter
    :param divide_symbol: Разделитель уровней заголовка.
    :type divide_symbol: str
    :return: Словарь с иерархией из заголовков.
    :rtype: dict
    """
    nested: dict = {}
    for key, value in row.items():
        converted = value_converter.convert(value)
        parts = key.split(divide_symbol)
        current = nested
        for part in parts[:-1]:
            current = current.setdefault(part, {})
        current[parts[-1]] = converted
    return nested


def _tabular_records(
    raw: list[list],
    header_builder: HeaderBuilder,
    column_mapper: ColumnMapper,
    value_converter: ValueConverter,
) -> list[dict]:
    """Разбирает плоский лист во вложенные записи."""
    frame = build_dataframe(raw, header_builder, column_mapper)
    frame = frame.replace("", None)
    return [
        row_to_nested_dicts(row, value_converter)
        for _, row in frame.iterrows()
    ]


class GroupSheetParser:
    """Парсер листа группы (название из шести цифр)."""

    def __init__(
        self,
        header_builder: HeaderBuilder,
        column_mapper: ColumnMapper,
        value_converter: ValueConverter,
    ) -> None:
        self._header_builder = header_builder
        self._column_mapper = column_mapper
        self._value_converter = value_converter

    def supports(self, sheet_title: str) -> bool:
        """Проверяет, что лист является группой.

        :param sheet_title: Название листа.
        :type sheet_title: str
        :return: ``True`` для названия из шести цифр.
        :rtype: bool
        """
        return sheet_title.isdigit() and len(sheet_title) == GROUP_TITLE_LENGTH

    def parse(self, sheet_title: str, raw: list[list]) -> ParsedSheet:
        """Разбирает лист группы.

        :param sheet_title: Название листа, оно же ``group_id``.
        :type sheet_title: str
        :param raw: Строки листа.
        :type raw: list[list]
        :return: Разобранный лист.
        :rtype: ParsedSheet
        """
        if not raw or len(raw) < 2:
            logger.warning("Лист группы %s пуст или содержит меньше 2 строк", sheet_title)
            return ParsedSheet(kind="group", title=sheet_title, records=[])

        records = _tabular_records(
            raw,
            self._header_builder,
            self._column_mapper,
            self._value_converter,
        )
        logger.info("Разобран лист группы %s, записей: %d", sheet_title, len(records))
        return ParsedSheet(kind="group", title=sheet_title, records=records)


class TopicsSheetParser:
    """Парсер листа с темами."""

    def __init__(
        self,
        header_builder: HeaderBuilder,
        column_mapper: ColumnMapper,
        value_converter: ValueConverter,
    ) -> None:
        self._header_builder = header_builder
        self._column_mapper = column_mapper
        self._value_converter = value_converter

    def supports(self, sheet_title: str) -> bool:
        """Проверяет, что лист содержит темы.

        :param sheet_title: Название листа.
        :type sheet_title: str
        :return: ``True``, если в названии есть «темы».
        :rtype: bool
        """
        return TOPICS_SHEET_MARKER in normalize(sheet_title)

    def parse(self, sheet_title: str, raw: list[list]) -> ParsedSheet:
        """Разбирает лист тем.

        :param sheet_title: Название листа.
        :type sheet_title: str
        :param raw: Строки листа.
        :type raw: list[list]
        :return: Разобранный лист.
        :rtype: ParsedSheet
        """
        if not raw or len(raw) < 2:
            logger.warning("Лист тем %s пуст или содержит меньше 2 строк", sheet_title)
            return ParsedSheet(kind="topics", title=sheet_title, records=[])

        records = _tabular_records(
            raw,
            self._header_builder,
            self._column_mapper,
            self._value_converter,
        )
        logger.info("Разобран лист тем %s, записей: %d", sheet_title, len(records))
        return ParsedSheet(kind="topics", title=sheet_title, records=records)


def parse_time_range(raw_time: object) -> dict[str, str]:
    """Разбивает строку времени на начало и конец.

    :param raw_time: Значение ячейки со временем.
    :type raw_time: object
    :return: Словарь с ключами ``start`` и ``end``.
    :rtype: dict[str, str]
    """
    text = str(raw_time).strip()
    if not text:
        return {"start": "", "end": ""}

    normalized = text.replace("—", "-").replace("–", "-")
    if "-" in normalized:
        start, end = normalized.split("-", 1)
        return {"start": start.strip(), "end": end.strip()}

    return {"start": text, "end": ""}


class MilestoneSheetParser:
    """Парсер листа с графиком опроцентовок."""

    def __init__(
        self,
        header_builder: HeaderBuilder,
        column_mapper: ColumnMapper,
    ) -> None:
        self._header_builder = header_builder
        self._column_mapper = column_mapper

    def supports(self, sheet_title: str) -> bool:
        """Проверяет, что лист содержит график опроцентовок.

        :param sheet_title: Название листа.
        :type sheet_title: str
        :return: ``True``, если в названии есть «график опроцентов».
        :rtype: bool
        """
        return MILESTONE_SHEET_MARKER in normalize(sheet_title)

    def parse(self, sheet_title: str, raw: list[list]) -> ParsedSheet:
        """Разбирает график опроцентовок.

        :param sheet_title: Название листа.
        :type sheet_title: str
        :param raw: Строки листа.
        :type raw: list[list]
        :return: Разобранный лист с ключами ``milestone_N``.
        :rtype: ParsedSheet
        """
        if not raw or len(raw) < 2:
            logger.warning(
                "Лист графика опроцентовок %s пуст или содержит меньше 2 строк",
                sheet_title,
            )
            return ParsedSheet(kind="milestones", title=sheet_title, records={})

        records = self._parse_sub_tables(
            raw,
            separator_text=MILESTONE_SEPARATOR,
            separator_key=MILESTONE_PREFIX,
        )
        logger.info(
            "Разобран лист графика опроцентовок %s, подтаблиц: %d",
            sheet_title,
            len(records),
        )
        return ParsedSheet(kind="milestones", title=sheet_title, records=records)

    def _parse_sub_tables(
        self,
        raw_table: list,
        separator_text: str,
        separator_key: str,
    ) -> dict[str, list[dict]]:
        """Разбирает лист, состоящий из нескольких подтаблиц.

        :param raw_table: Строки листа.
        :type raw_table: list
        :param separator_text: Текст, по которому ищется строка-разделитель.
        :type separator_text: str
        :param separator_key: Префикс ключа подтаблицы.
        :type separator_key: str
        :return: Записи по ключам ``milestone_N``.
        :rtype: dict[str, list[dict]]
        """
        header_row_index = -1
        col_indices: list[int] = []
        table_names: list[str] = []

        for row_index, row in enumerate(raw_table):
            previous_cell = ""
            for col_index, cell in enumerate(row):
                cell_text = normalize(cell)
                if separator_text in cell_text and previous_cell != cell_text:
                    match = re.search(r"\d+", cell_text)
                    if match is None:
                        logger.warning(
                            "Заголовок опроцентовки без номера пропущен"
                        )
                        previous_cell = cell_text
                        continue
                    header_row_index = row_index
                    col_indices.append(col_index)
                    table_names.append(f"{separator_key}{match.group()}")
                previous_cell = cell_text
            if col_indices:
                break

        if not col_indices:
            return {}

        sub_tables: dict[str, list[dict]] = {}
        for index, start_col in enumerate(col_indices):
            end_col = (
                col_indices[index + 1]
                if index + 1 < len(col_indices)
                else len(raw_table[header_row_index])
            )
            table_name = table_names[index]

            sub_rows = self._extract_sub_rows(
                raw_table, header_row_index, start_col, end_col
            )
            if len(sub_rows) < 2:
                continue

            sub_rows = self._trim_trailing_columns(sub_rows)
            frame = build_dataframe(
                sub_rows, self._header_builder, self._column_mapper
            )
            frame = frame.loc[:, ~frame.columns.duplicated()].copy()

            if "examiner" in frame.columns:
                frame["examiner"] = frame["examiner"].replace("", pd.NA).ffill()
            if "numb" in frame.columns:
                frame["numb"] = frame["numb"].replace("", pd.NA).ffill()

            if "topic" in frame.columns:
                frame = frame.dropna(subset=["topic"])
                frame = frame[frame["topic"].astype(str).str.strip() != ""]

            if "time" in frame.columns:
                frame["time"] = frame["time"].apply(parse_time_range)

            frame = frame.fillna("")
            sub_tables[table_name] = frame.to_dict(orient="records")

        return sub_tables

    @staticmethod
    def _extract_sub_rows(
        raw_table: list,
        header_row_index: int,
        start_col: int,
        end_col: int,
    ) -> list[list]:
        """Вырезает строки одной подтаблицы и убирает пустые строки."""
        sub_rows: list[list] = []
        for row in raw_table[header_row_index + 1 :]:
            padded_row = (
                row + [""] * (end_col - len(row)) if len(row) < end_col else row
            )
            sub_row = padded_row[start_col:end_col]
            if any(str(cell).strip() for cell in sub_row):
                sub_rows.append(sub_row)
        return sub_rows

    @staticmethod
    def _trim_trailing_columns(rows: list[list]) -> list[list]:
        """Обрезает пустые столбцы справа."""
        if not rows:
            return rows

        num_cols = len(rows[0])
        last_valid_col = -1
        for col_index in range(num_cols):
            if any(
                str(row[col_index]).strip() != ""
                for row in rows
                if col_index < len(row)
            ):
                last_valid_col = col_index

        if last_valid_col == -1:
            return rows
        return [row[: last_valid_col + 1] for row in rows]
