from dataclasses import FrozenInstanceError
from datetime import datetime, timezone
from types import MappingProxyType

import pytest

from app.domain.parsed import ParsedSheet, ParsedSpreadsheet
from app.domain.raw import RawSpreadsheet, SpreadsheetRef
from app.domain.snapshot import Snapshot
from app.schemas import (
    GroupOut,
    MilestoneScheduleOut,
    StudentOut,
    TopicOut,
)


def _topic() -> TopicOut:
    return TopicOut(id="1", year=2026, topic="Тема")


def _group() -> GroupOut:
    return GroupOut(
        group_id="111102",
        students=[StudentOut(number=1, name="Студент")],
    )


class TestRawDomain:
    def test_spreadsheet_ref_is_frozen(self) -> None:
        ref = SpreadsheetRef(id="id", title="Таблица")

        with pytest.raises(FrozenInstanceError):
            ref.title = "Другое"  # type: ignore[misc]

    def test_spreadsheet_ref_modified_time_defaults_to_none(self) -> None:
        ref = SpreadsheetRef(id="id", title="Таблица")

        assert ref.modified_time is None

    def test_raw_spreadsheet_holds_sheets(self) -> None:
        ref = SpreadsheetRef(id="id", title="Таблица")
        raw = RawSpreadsheet(ref=ref, sheets={"Темы": [["a", "b"]]})

        assert raw.ref is ref
        assert raw.sheets["Темы"] == [["a", "b"]]


class TestParsedDomain:
    def test_parsed_sheet_accepts_record_list(self) -> None:
        sheet = ParsedSheet(kind="group", title="111102", records=[{"topic": "X"}])

        assert sheet.kind == "group"
        assert sheet.title == "111102"
        assert sheet.records == [{"topic": "X"}]

    def test_parsed_sheet_accepts_record_mapping(self) -> None:
        records = {"milestone_1": [{"topic": "X"}]}
        sheet = ParsedSheet(kind="milestones", title="График", records=records)

        assert sheet.records == records

    def test_parsed_spreadsheet_keeps_year_as_int(self) -> None:
        parsed = ParsedSpreadsheet(year=2026, title="ТЕСТ 2026", sheets=[])

        assert parsed.year == 2026
        assert parsed.sheets == []


class TestSnapshot:
    def test_nested_collections_are_immutable(self) -> None:
        schedule = MilestoneScheduleOut(year=2026)
        updated_at = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)

        snapshot = Snapshot(
            topics=[_topic()],  # type: ignore[arg-type]
            groups=[_group()],  # type: ignore[arg-type]
            milestones={2026: {None: schedule}},
            updated_at=updated_at,
        )

        assert isinstance(snapshot.topics, tuple)
        assert isinstance(snapshot.groups, tuple)
        assert isinstance(snapshot.milestones, MappingProxyType)
        assert isinstance(snapshot.milestones[2026], MappingProxyType)
        assert snapshot.milestones[2026][None] is schedule
        assert snapshot.updated_at == updated_at

    def test_snapshot_attributes_are_frozen(self) -> None:
        snapshot = Snapshot(
            topics=(),
            groups=(),
            milestones={},
            updated_at=datetime(2026, 12, 2, tzinfo=timezone.utc),
        )

        with pytest.raises(FrozenInstanceError):
            snapshot.topics = ()  # type: ignore[misc]

    def test_milestones_mapping_cannot_be_changed(self) -> None:
        snapshot = Snapshot(
            topics=(),
            groups=(),
            milestones={2026: {None: MilestoneScheduleOut(year=2026)}},
            updated_at=datetime(2026, 12, 2, tzinfo=timezone.utc),
        )

        with pytest.raises(TypeError):
            snapshot.milestones[2027] = {  # type: ignore[index]
                None: MilestoneScheduleOut(year=2027)
            }

    def test_empty_snapshot_is_valid(self) -> None:
        snapshot = Snapshot(
            topics=(),
            groups=(),
            milestones={},
            updated_at=datetime(2026, 12, 2, tzinfo=timezone.utc),
        )

        assert snapshot.topics == ()
        assert snapshot.groups == ()
        assert dict(snapshot.milestones) == {}
