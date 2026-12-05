import logging

import pytest

from app.domain.parsed import ParsedSheet
from app.domain.raw import RawSpreadsheet, SpreadsheetRef
from app.parsing.registry import ParserRegistry, SpreadsheetParser


class FakeParser:
    def __init__(
        self,
        sheet_title: str,
        error: Exception | None = None,
    ) -> None:
        self._sheet_title = sheet_title
        self._error = error
        self.calls: list[str] = []

    def supports(self, sheet_title: str) -> bool:
        return sheet_title == self._sheet_title

    def parse(self, sheet_title: str, raw: list[list]) -> ParsedSheet:
        self.calls.append(sheet_title)
        if self._error is not None:
            raise self._error
        return ParsedSheet(kind="group", title=sheet_title, records=[])


class TestParserRegistry:
    def test_returns_first_matching_parser(self) -> None:
        first = FakeParser("sheet")
        second = FakeParser("sheet")
        registry = ParserRegistry([first, second])

        assert registry.resolve("sheet") is first

    def test_returns_none_without_match(self) -> None:
        registry = ParserRegistry([FakeParser("sheet")])

        assert registry.resolve("other") is None


class TestSpreadsheetParser:
    def test_extracts_first_year(self) -> None:
        parser = SpreadsheetParser(ParserRegistry([FakeParser("sheet")]))
        raw = RawSpreadsheet(
            ref=SpreadsheetRef(id="id", title="ТЕСТ 2026 2027"),
            sheets={"sheet": []},
        )

        parsed = parser.parse(raw)

        assert parsed is not None
        assert parsed.year == 2026
        assert parsed.title == "ТЕСТ 2026 2027"

    def test_skips_spreadsheet_without_year(self, caplog) -> None:
        fake = FakeParser("sheet")
        parser = SpreadsheetParser(ParserRegistry([fake]))
        raw = RawSpreadsheet(
            ref=SpreadsheetRef(id="id", title="Без года"),
            sheets={"sheet": []},
        )

        with caplog.at_level(logging.WARNING):
            parsed = parser.parse(raw)

        assert parsed is None
        assert fake.calls == []
        assert "без года" in caplog.text

    def test_skips_unknown_sheets(self, caplog) -> None:
        parser = SpreadsheetParser(ParserRegistry([FakeParser("known")]))
        raw = RawSpreadsheet(
            ref=SpreadsheetRef(id="id", title="ТЕСТ 2026"),
            sheets={"unknown": []},
        )

        with caplog.at_level(logging.INFO):
            parsed = parser.parse(raw)

        assert parsed is not None
        assert parsed.sheets == []
        assert "Неизвестный тип листа" in caplog.text

    def test_parses_known_sheets(self) -> None:
        parser = SpreadsheetParser(
            ParserRegistry([FakeParser("first"), FakeParser("second")])
        )
        raw = RawSpreadsheet(
            ref=SpreadsheetRef(id="id", title="ТЕСТ 2026"),
            sheets={"first": [], "second": []},
        )

        parsed = parser.parse(raw)

        assert parsed is not None
        assert [sheet.title for sheet in parsed.sheets] == ["first", "second"]

    def test_isolates_sheet_error(self, caplog) -> None:
        broken = FakeParser("broken", error=ValueError("bad data"))
        good = FakeParser("good")
        parser = SpreadsheetParser(ParserRegistry([broken, good]))
        raw = RawSpreadsheet(
            ref=SpreadsheetRef(id="id", title="ТЕСТ 2026"),
            sheets={"broken": [], "good": []},
        )

        with caplog.at_level(logging.ERROR):
            parsed = parser.parse(raw)

        assert parsed is not None
        assert [sheet.title for sheet in parsed.sheets] == ["good"]
        assert "Не удалось разобрать лист broken" in caplog.text

    @pytest.mark.parametrize(
        ("title", "expected"),
        [
            ("Курсовой проект 2026 ВЕСНА", "spring"),
            ("КП 2026 Весна", "spring"),
            ("кп 2026 весна", "spring"),
            ("КП 2026 ОСЕНЬ", "autumn"),
            ("КП 2026 Осень", "autumn"),
            ("кп 2026 осень", "autumn"),
            ("КП 2026", None),
        ],
    )
    def test_detects_season_from_spreadsheet_title(
        self,
        title: str,
        expected: str | None,
    ) -> None:
        parser = SpreadsheetParser(ParserRegistry([]))
        raw = RawSpreadsheet(
            ref=SpreadsheetRef(id="id", title=title),
            sheets={},
        )

        parsed = parser.parse(raw)

        assert parsed is not None
        assert parsed.season == expected

    def test_ambiguous_season_skips_spreadsheet(self, caplog) -> None:
        fake = FakeParser("sheet")
        parser = SpreadsheetParser(ParserRegistry([fake]))
        raw = RawSpreadsheet(
            ref=SpreadsheetRef(id="id", title="КП 2026 весна осень"),
            sheets={"sheet": []},
        )

        with caplog.at_level(logging.WARNING):
            parsed = parser.parse(raw)

        assert parsed is None
        assert fake.calls == []
        assert "неоднозначным сезоном" in caplog.text

    def test_season_is_not_taken_from_sheet_title(self) -> None:
        parser = SpreadsheetParser(ParserRegistry([FakeParser("Весна")]))
        raw = RawSpreadsheet(
            ref=SpreadsheetRef(id="id", title="ТЕСТ 2026"),
            sheets={"Весна": []},
        )

        parsed = parser.parse(raw)

        assert parsed is not None
        assert parsed.season is None
