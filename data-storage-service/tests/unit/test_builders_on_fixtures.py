import json
from datetime import datetime
from pathlib import Path

from app.builders.groups import GroupsBuilder
from app.builders.milestones import MilestonesBuilder
from app.builders.topics import TopicsBuilder
from app.domain.parsed import ParsedSpreadsheet
from app.parsing.sheet_parsers import (
    GroupSheetParser,
    MilestoneSheetParser,
    TopicsSheetParser,
)


def _load(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def _spreadsheet(year: int, title: str, sheets: list) -> ParsedSpreadsheet:
    return ParsedSpreadsheet(year=year, title=title, sheets=sheets)


class TestBuildersOnParserFixtures:
    def test_group_fixture_builds_group(
        self, group_parser: GroupSheetParser, fixtures_dir: Path
    ) -> None:
        sheet = group_parser.parse(
            "111102", _load(fixtures_dir / "raw_group_111102.json")
        )
        parsed = [_spreadsheet(2026, "ТЕСТ 2026", [sheet])]

        groups = GroupsBuilder().build(parsed)

        assert len(groups) == 1
        group = groups[0]
        assert group.group_id == "111102"
        assert group.year == 2026
        assert len(group.students) == 2
        first = group.students[0]
        assert first.number == 1
        assert first.name == "Иванов Иван"
        assert first.topic_title == "Тема А"
        assert first.topic_comment == "Хорошая"
        assert first.curator_note == "Замечание"
        assert first.curator_penalty_point == 2

    def test_topics_fixture_builds_topics(
        self, topics_parser: TopicsSheetParser, fixtures_dir: Path
    ) -> None:
        sheet = topics_parser.parse(
            "Темы", _load(fixtures_dir / "raw_topics.json")
        )
        parsed = [_spreadsheet(2026, "ТЕСТ 2026", [sheet])]

        topics = TopicsBuilder().build(parsed)

        assert [topic.topic for topic in topics] == ["Тема 1", "Тема 2"]
        assert all(topic.is_used is False for topic in topics)
        assert topics[0].technologies == "Python"
        assert topics[1].description is None
        assert topics[1].technologies is None

    def test_milestones_fixture_builds_schedule(
        self,
        milestone_parser: MilestoneSheetParser,
        fixtures_dir: Path,
    ) -> None:
        sheet = milestone_parser.parse(
            "График опроцентов 2026",
            _load(fixtures_dir / "raw_milestones.json"),
        )
        parsed = [_spreadsheet(2026, "ТЕСТ 2026", [sheet])]

        schedule = MilestonesBuilder().build(parsed)[2026][None]

        first = schedule.milestones["milestone_1"][0]
        second = schedule.milestones["milestone_2"][0]
        assert first.examiner == "Иванов"
        assert first.topic_title == "Тема А"
        assert first.start == datetime(2026, 4, 9, 10, 0)
        assert first.end == datetime(2026, 4, 9, 10, 30)
        assert first.hold_format == "очно"
        assert second.examiner == "Петров"
        assert second.start == datetime(2026, 4, 10, 12, 0)
        assert second.hold_format == "онлайн"
