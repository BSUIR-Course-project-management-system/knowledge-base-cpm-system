import json
import logging
from pathlib import Path

import pytest

from app.domain.raw import RawSpreadsheet, SpreadsheetRef
from app.parsing.sheet_parsers import (
    GroupSheetParser,
    MilestoneSheetParser,
    TopicsSheetParser,
    parse_time_range,
)


def _load(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


class TestSupports:
    def test_group_sheet(self, group_parser: GroupSheetParser) -> None:
        assert group_parser.supports("111102") is True
        assert group_parser.supports("11110") is False
        assert group_parser.supports("1111022") is False
        assert group_parser.supports("Темы") is False

    def test_topics_sheet(self, topics_parser: TopicsSheetParser) -> None:
        assert topics_parser.supports("Темы") is True
        assert topics_parser.supports("Темы 2026") is True
        assert topics_parser.supports("ТЕМЫ") is True
        assert topics_parser.supports("Тема") is False

    def test_milestones_sheet(
        self, milestone_parser: MilestoneSheetParser
    ) -> None:
        assert milestone_parser.supports("График опроцентов 2026") is True
        assert milestone_parser.supports("ГРАФИК ОПРОЦЕНТОВ") is True
        assert milestone_parser.supports("График") is False


class TestGoldenFixtures:
    def test_group_matches_legacy_parser(
        self,
        group_parser: GroupSheetParser,
        fixtures_dir: Path,
    ) -> None:
        raw = _load(fixtures_dir / "raw_group_111102.json")
        expected = _load(fixtures_dir / "expected_group_111102.json")

        parsed = group_parser.parse("111102", raw)

        assert parsed.kind == "group"
        assert parsed.title == "111102"
        assert parsed.records == expected

    def test_topics_matches_legacy_parser(
        self,
        topics_parser: TopicsSheetParser,
        fixtures_dir: Path,
    ) -> None:
        raw = _load(fixtures_dir / "raw_topics.json")
        expected = _load(fixtures_dir / "expected_topics.json")

        parsed = topics_parser.parse("Темы", raw)

        assert parsed.kind == "topics"
        assert parsed.title == "Темы"
        assert parsed.records == expected

    def test_milestones_matches_legacy_parser(
        self,
        milestone_parser: MilestoneSheetParser,
        fixtures_dir: Path,
    ) -> None:
        raw = _load(fixtures_dir / "raw_milestones.json")
        expected = _load(fixtures_dir / "expected_milestones.json")

        parsed = milestone_parser.parse("График опроцентов 2026", raw)

        assert parsed.kind == "milestones"
        assert parsed.title == "График опроцентов 2026"
        assert parsed.records == expected


class TestEmptySheets:
    def test_group_empty_returns_empty_records(
        self, group_parser: GroupSheetParser, caplog
    ) -> None:
        with caplog.at_level(logging.WARNING):
            parsed = group_parser.parse("111102", [])

        assert parsed.kind == "group"
        assert parsed.records == []
        assert "меньше 2 строк" in caplog.text

    def test_topics_one_row_returns_empty_records(
        self, topics_parser: TopicsSheetParser, caplog
    ) -> None:
        with caplog.at_level(logging.WARNING):
            parsed = topics_parser.parse("Темы", [["Тема"]])

        assert parsed.records == []
        assert "меньше 2 строк" in caplog.text

    def test_milestones_empty_returns_empty_mapping(
        self, milestone_parser: MilestoneSheetParser, caplog
    ) -> None:
        with caplog.at_level(logging.WARNING):
            parsed = milestone_parser.parse("График опроцентов", [])

        assert parsed.records == {}
        assert "меньше 2 строк" in caplog.text

    def test_group_constant_first_column_does_not_crash(
        self, group_parser: GroupSheetParser
    ) -> None:
        raw = [
            ["X", "Тема"],
            ["X", "Тема А"],
            ["X", "Тема Б"],
        ]

        parsed = group_parser.parse("111102", raw)

        assert parsed.records == []


class TestMilestoneSubTables:
    def test_header_without_number_is_skipped(
        self, milestone_parser: MilestoneSheetParser, caplog
    ) -> None:
        raw = [
            ["Опроцентовка", "Опроцентовка"],
            ["Тема", "Проверяющий"],
            ["Тема А", "Иванов"],
        ]

        with caplog.at_level(logging.WARNING):
            records = milestone_parser._parse_sub_tables(
                raw, separator_text="опроцентов", separator_key="milestone_"
            )

        assert records == {}
        assert "без номера" in caplog.text

    def test_duplicate_columns_keep_first(self, milestone_parser) -> None:
        raw = [
            ["Опроцентовка 1", "Опроцентовка 1", "Опроцентовка 1"],
            ["Тема", "Тема", "Проверяющий"],
            ["Тема А", "Тема Б", "Иванов"],
            ["Тема В", "Тема Г", "Петров"],
        ]

        records = milestone_parser._parse_sub_tables(
            raw, separator_text="опроцентов", separator_key="milestone_"
        )

        assert [row["topic"] for row in records["milestone_1"]] == [
            "Тема А",
            "Тема В",
        ]

    def test_rows_without_topic_are_dropped(self, milestone_parser) -> None:
        raw = [
            ["Опроцентовка 1", "Опроцентовка 1", "Опроцентовка 1"],
            ["Тема", "Проверяющий", "Время"],
            ["", "Иванов", "10:00-10:30"],
            ["Тема Б", "Петров", "10:30-11:00"],
        ]

        records = milestone_parser._parse_sub_tables(
            raw, separator_text="опроцентов", separator_key="milestone_"
        )

        assert [row["topic"] for row in records["milestone_1"]] == ["Тема Б"]


class TestParseTimeRange:
    @pytest.mark.parametrize("separator", ["-", "—", "–"])
    def test_supported_separators(self, separator: str) -> None:
        assert parse_time_range(f"10:00{separator}12:00") == {
            "start": "10:00",
            "end": "12:00",
        }

    def test_single_time(self) -> None:
        assert parse_time_range("10:00") == {"start": "10:00", "end": ""}

    def test_empty_value(self) -> None:
        assert parse_time_range("") == {"start": "", "end": ""}

    def test_strips_spaces(self) -> None:
        assert parse_time_range("  9:00 - 11:00  ") == {
            "start": "9:00",
            "end": "11:00",
        }

    def test_none_follows_legacy_behaviour(self) -> None:
        assert parse_time_range(None) == {"start": "None", "end": ""}


class TestSpreadsheetParserOnFixtures:
    def test_parses_all_sheet_types(
        self,
        spreadsheet_parser,
        fixtures_dir: Path,
    ) -> None:
        raw = RawSpreadsheet(
            ref=SpreadsheetRef(id="spreadsheet-id", title="ТЕСТ 2026"),
            sheets={
                "111102": _load(fixtures_dir / "raw_group_111102.json"),
                "Темы": _load(fixtures_dir / "raw_topics.json"),
                "График опроцентов 2026": _load(
                    fixtures_dir / "raw_milestones.json"
                ),
                "Неизвестный лист": [["значение"]],
            },
        )

        parsed = spreadsheet_parser.parse(raw)

        assert parsed is not None
        assert parsed.year == 2026
        assert [sheet.kind for sheet in parsed.sheets] == [
            "group",
            "topics",
            "milestones",
        ]
        assert len(parsed.sheets[0].records) == 2
        assert len(parsed.sheets[1].records) == 2
        assert set(parsed.sheets[2].records) == {"milestone_1", "milestone_2"}

    def test_empty_and_single_row_sheets_do_not_break_parsing(
        self,
        spreadsheet_parser,
    ) -> None:
        raw = RawSpreadsheet(
            ref=SpreadsheetRef(id="spreadsheet-id", title="ТЕСТ 2026"),
            sheets={
                "111102": [],
                "Темы": [["Тема"]],
                "График опроцентов 2026": [],
            },
        )

        parsed = spreadsheet_parser.parse(raw)

        assert parsed is not None
        assert [sheet.kind for sheet in parsed.sheets] == [
            "group",
            "topics",
            "milestones",
        ]
        assert all(sheet.records in ([], {}) for sheet in parsed.sheets)
