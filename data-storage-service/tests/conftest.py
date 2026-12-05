import json
import socket
from pathlib import Path

import pytest

from app.parsing.columns import ColumnMapper
from app.parsing.headers import HeaderBuilder
from app.parsing.registry import ParserRegistry, SpreadsheetParser
from app.parsing.sheet_parsers import (
    GroupSheetParser,
    MilestoneSheetParser,
    TopicsSheetParser,
)
from app.parsing.values import ValueConverter

SERVICE_ROOT = Path(__file__).resolve().parents[1]
MAPPINGS_DIR = SERVICE_ROOT / "app" / "config" / "mappings"
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture(autouse=True)
def block_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Запрещает реальные сетевые подключения во всём наборе тестов."""

    def fail(*args, **kwargs):
        raise AssertionError("Сетевые подключения в тестах запрещены")

    monkeypatch.setattr(socket.socket, "connect", fail)
    monkeypatch.setattr(socket.socket, "connect_ex", fail)
    monkeypatch.setattr(socket, "create_connection", fail)


@pytest.fixture(scope="session")
def fixtures_dir() -> Path:
    """Каталог синтетических фикстур."""
    return FIXTURES_DIR


@pytest.fixture(scope="session")
def column_mapping() -> dict[str, list[str]]:
    """Прямой маппинг столбцов."""
    return json.loads(
        (MAPPINGS_DIR / "column_mapping.json").read_text(encoding="utf-8")
    )


@pytest.fixture(scope="session")
def boolean_mapping() -> dict[str, dict[str, bool]]:
    """Маппинг boolean-значений."""
    return json.loads(
        (MAPPINGS_DIR / "boolean_mapping.json").read_text(encoding="utf-8")
    )


@pytest.fixture
def header_builder() -> HeaderBuilder:
    """Построитель заголовков с боевым разделителем."""
    return HeaderBuilder()


@pytest.fixture
def column_mapper(column_mapping: dict[str, list[str]]) -> ColumnMapper:
    """Маппер столбцов на боевом маппинге."""
    return ColumnMapper(column_mapping)


@pytest.fixture
def value_converter(
    boolean_mapping: dict[str, dict[str, bool]],
) -> ValueConverter:
    """Преобразователь значений на боевом boolean-маппинге."""
    return ValueConverter(boolean_mapping)


@pytest.fixture
def group_parser(
    header_builder: HeaderBuilder,
    column_mapper: ColumnMapper,
    value_converter: ValueConverter,
) -> GroupSheetParser:
    """Парсер листа группы."""
    return GroupSheetParser(header_builder, column_mapper, value_converter)


@pytest.fixture
def topics_parser(
    header_builder: HeaderBuilder,
    column_mapper: ColumnMapper,
    value_converter: ValueConverter,
) -> TopicsSheetParser:
    """Парсер листа тем."""
    return TopicsSheetParser(header_builder, column_mapper, value_converter)


@pytest.fixture
def milestone_parser(
    header_builder: HeaderBuilder,
    column_mapper: ColumnMapper,
) -> MilestoneSheetParser:
    """Парсер графика опроцентовок."""
    return MilestoneSheetParser(header_builder, column_mapper)


@pytest.fixture
def parser_registry(
    group_parser: GroupSheetParser,
    topics_parser: TopicsSheetParser,
    milestone_parser: MilestoneSheetParser,
) -> ParserRegistry:
    """Реестр боевых парсеров листов."""
    return ParserRegistry([group_parser, topics_parser, milestone_parser])


@pytest.fixture
def spreadsheet_parser(parser_registry: ParserRegistry) -> SpreadsheetParser:
    """Парсер таблицы с боевым реестром."""
    return SpreadsheetParser(parser_registry)
