from datetime import datetime

import pytest

from app.builders.milestones import MilestonesBuilder
from app.domain.parsed import ParsedSheet, ParsedSpreadsheet
from app.schemas import Season


def _spreadsheet(
    year: int,
    title: str,
    records: dict[str, list[dict]],
    season: Season | None = None,
) -> ParsedSpreadsheet:
    return ParsedSpreadsheet(
        year=year,
        title=title,
        sheets=[
            ParsedSheet(kind="milestones", title="График", records=records)
        ],
        season=season,
    )


def _row(**overrides) -> dict:
    row = {
        "topic": "Тема А",
        "examiner": "Иванов",
        "numb": "1",
        "day": "09.04",
        "time": {"start": "10:00", "end": "10:30"},
        "format": "очно",
        "note": "Примечание",
    }
    row.update(overrides)
    return row


class TestMilestonesBuilder:
    def test_maps_all_fields(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                {"milestone_1": [_row()]},
            )
        ]

        schedule = MilestonesBuilder().build(parsed)

        milestone = schedule[2026][None].milestones["milestone_1"][0]
        assert milestone.id == "1"
        assert milestone.examiner == "Иванов"
        assert milestone.topic_title == "Тема А"
        assert milestone.start == datetime(2026, 4, 9, 10, 0)
        assert milestone.end == datetime(2026, 4, 9, 10, 30)
        assert milestone.hold_format == "очно"
        assert milestone.note == "Примечание"

    def test_always_has_three_milestone_keys(self) -> None:
        parsed = [
            _spreadsheet(2026, "ТЕСТ 2026", {"milestone_1": [_row()]})
        ]

        schedule = MilestonesBuilder().build(parsed)[2026][None]

        assert list(schedule.milestones) == [
            "milestone_1",
            "milestone_2",
            "milestone_3",
        ]
        assert schedule.milestones["milestone_2"] == []
        assert schedule.milestones["milestone_3"] == []

    def test_empty_milestone_sheet_keeps_year(self) -> None:
        parsed = [_spreadsheet(2026, "ТЕСТ 2026", {})]

        schedule = MilestonesBuilder().build(parsed)

        assert set(schedule) == {2026}
        assert schedule[2026][None].milestones == {
            "milestone_1": [],
            "milestone_2": [],
            "milestone_3": [],
        }

    def test_missing_examiner_or_topic_is_skipped(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                {
                    "milestone_1": [
                        _row(examiner=""),
                        _row(topic=""),
                        _row(topic="Тема Б"),
                    ]
                },
            )
        ]

        milestones = MilestonesBuilder().build(parsed)[2026][None].milestones[
            "milestone_1"
        ]

        assert [milestone.topic_title for milestone in milestones] == ["Тема Б"]

    def test_invalid_day_is_skipped(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                {"milestone_1": [_row(day="31.02"), _row(topic="Тема Б")]},
            )
        ]

        milestones = MilestonesBuilder().build(parsed)[2026][None].milestones[
            "milestone_1"
        ]

        assert [milestone.topic_title for milestone in milestones] == ["Тема Б"]

    @pytest.mark.parametrize(
        "time_value",
        [
            {},
            {"start": "10:00"},
            {"start": "10:00", "end": ""},
            {"start": "25:00", "end": "26:00"},
            "10:00",
        ],
    )
    def test_invalid_time_is_skipped(self, time_value: object) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                {"milestone_1": [_row(time=time_value)]},
            )
        ]

        assert MilestonesBuilder().build(parsed)[2026][None].milestones["milestone_1"] == []

    def test_accepts_time_range_string(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                {"milestone_1": [_row(time="10:00—11:00")]},
            )
        ]

        milestone = MilestonesBuilder().build(parsed)[2026][None].milestones[
            "milestone_1"
        ][0]

        assert milestone.start == datetime(2026, 4, 9, 10, 0)
        assert milestone.end == datetime(2026, 4, 9, 11, 0)

    def test_empty_format_and_note(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                {"milestone_1": [_row(format="", note="")]},
            )
        ]

        milestone = MilestonesBuilder().build(parsed)[2026][None].milestones[
            "milestone_1"
        ][0]

        assert milestone.hold_format == ""
        assert milestone.note is None

    def test_milestone_after_third_is_ignored(self, caplog) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                {
                    "milestone_4": [_row(topic="Лишняя")],
                    "milestone_1": [_row()],
                },
            )
        ]

        schedule = MilestonesBuilder().build(parsed)[2026][None]

        assert len(schedule.milestones["milestone_1"]) == 1
        assert "milestone_4" not in schedule.milestones
        assert "пропущена" in caplog.text

    def test_identical_records_are_not_deduplicated(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                {"milestone_1": [_row(), _row()]},
            )
        ]

        milestones = MilestonesBuilder().build(parsed)[2026][None].milestones[
            "milestone_1"
        ]

        assert len(milestones) == 2
        assert [milestone.id for milestone in milestones] == ["1", "2"]

    def test_ids_are_global_and_sorted_by_year_and_key(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                {
                    "milestone_2": [_row(topic="Тема 2026-2")],
                    "milestone_1": [_row(topic="Тема 2026-1")],
                },
            ),
            _spreadsheet(
                2025,
                "ТЕСТ 2025",
                {"milestone_1": [_row(topic="Тема 2025-1")]},
            ),
        ]

        schedule = MilestonesBuilder().build(parsed)

        assert schedule[2025][None].milestones["milestone_1"][0].id == "1"
        assert schedule[2026][None].milestones["milestone_1"][0].id == "2"
        assert schedule[2026][None].milestones["milestone_2"][0].id == "3"

    def test_same_year_from_multiple_spreadsheets_is_merged(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026 А",
                {"milestone_1": [_row(topic="Тема Б")]},
            ),
            _spreadsheet(
                2026,
                "ТЕСТ 2026 Б",
                {"milestone_1": [_row(topic="Тема А")]},
            ),
        ]

        milestones = MilestonesBuilder().build(parsed)[2026][None].milestones[
            "milestone_1"
        ]

        assert [milestone.topic_title for milestone in milestones] == [
            "Тема А",
            "Тема Б",
        ]
        assert [milestone.id for milestone in milestones] == ["1", "2"]

    def test_day_with_year(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                {"milestone_1": [_row(day="09.04.2025")]},
            )
        ]

        milestone = MilestonesBuilder().build(parsed)[2026][None].milestones[
            "milestone_1"
        ][0]

        assert milestone.start.year == 2025

    def test_textual_day_and_range(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                {"milestone_1": [_row(day="28 сентября — 2 октября")]},
            )
        ]

        milestone = MilestonesBuilder().build(parsed)[2026][None].milestones[
            "milestone_1"
        ][0]

        assert milestone.start == datetime(2026, 9, 28, 10, 0)
    def test_unsupported_year_is_skipped(self) -> None:
        parsed = [
            _spreadsheet(1800, "ТЕСТ 1800", {"milestone_1": [_row()]})
        ]

        assert MilestonesBuilder().build(parsed) == {}

    def test_seasons_of_one_year_are_not_merged(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "КП 2026 Осень",
                {"milestone_1": [_row(topic="Осенняя")]},
                season="autumn",
            ),
            _spreadsheet(
                2026,
                "КП 2026 Весна",
                {"milestone_1": [_row(topic="Весенняя")]},
                season="spring",
            ),
        ]

        schedules = MilestonesBuilder().build(parsed)[2026]

        assert set(schedules) == {"autumn", "spring"}
        assert schedules["autumn"].season == "autumn"
        assert schedules["spring"].season == "spring"
        assert [
            milestone.topic_title
            for milestone in schedules["autumn"].milestones["milestone_1"]
        ] == ["Осенняя"]
        assert [
            milestone.topic_title
            for milestone in schedules["spring"].milestones["milestone_1"]
        ] == ["Весенняя"]

    def test_ids_follow_season_order(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "КП 2026 Весна",
                {"milestone_1": [_row(topic="Весенняя")]},
                season="spring",
            ),
            _spreadsheet(
                2026,
                "КП 2026 Осень",
                {"milestone_1": [_row(topic="Осенняя")]},
                season="autumn",
            ),
        ]

        schedules = MilestonesBuilder().build(parsed)[2026]

        assert schedules["autumn"].milestones["milestone_1"][0].id == "1"
        assert schedules["spring"].milestones["milestone_1"][0].id == "2"

    def test_ids_do_not_depend_on_spreadsheet_order(self) -> None:
        spring = _spreadsheet(
            2026,
            "КП 2026 Весна",
            {"milestone_1": [_row(topic="Весенняя")]},
            season="spring",
        )
        autumn = _spreadsheet(
            2026,
            "КП 2026 Осень",
            {"milestone_1": [_row(topic="Осенняя")]},
            season="autumn",
        )

        first = MilestonesBuilder().build([spring, autumn])
        second = MilestonesBuilder().build([autumn, spring])

        assert first == second
