import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.adapters.fixture_source import FixtureSource
from app.adapters.json_repository import JsonSnapshotRepository
from app.application.refresh_service import RefreshService
from app.application.refresh_state import RefreshState
from app.application.snapshot_holder import SnapshotHolder
from app.builders.groups import GroupsBuilder
from app.builders.milestones import MilestonesBuilder
from app.builders.topics import TopicsBuilder
from app.core.exceptions import (
    SaveError,
    SheetsApiError,
    SheetsRateLimitError,
)
from app.domain.raw import RawSpreadsheet, SpreadsheetRef
from app.parsing.registry import SpreadsheetParser

FIXED_NOW = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)


def _fixture_sheets(fixtures_dir: Path) -> dict[str, list[list]]:
    return {
        "111102": json.loads(
            (fixtures_dir / "raw_group_111102.json").read_text(encoding="utf-8")
        ),
        "Темы": json.loads(
            (fixtures_dir / "raw_topics.json").read_text(encoding="utf-8")
        ),
        "График опроцентов 2026": json.loads(
            (fixtures_dir / "raw_milestones.json").read_text(encoding="utf-8")
        ),
    }


def _write_workbook(
    path: Path,
    fixtures_dir: Path,
    title: str = "ТЕСТ 2026",
    sheets: dict[str, list[list]] | None = None,
) -> Path:
    payload = {
        "id-1": {
            "title": title,
            "modified_time": None,
            "sheets": sheets if sheets is not None else _fixture_sheets(fixtures_dir),
        }
    }
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


class FailingRepository:
    def __init__(self) -> None:
        self.saved = False

    def load(self):
        return None

    def save(self, snapshot) -> None:
        self.saved = True
        raise SaveError("disk is full")


class RateLimitSource:
    def list_spreadsheets(self) -> list[SpreadsheetRef]:
        return [SpreadsheetRef(id="id-1", title="ТЕСТ 2026")]

    def fetch(self, ref: SpreadsheetRef) -> RawSpreadsheet:
        raise SheetsRateLimitError("quota")


class PartialSource:
    def list_spreadsheets(self) -> list[SpreadsheetRef]:
        return [
            SpreadsheetRef(id="bad", title="ТЕСТ 2026"),
            SpreadsheetRef(id="id-1", title="ТЕСТ 2026"),
        ]

    def __init__(self, good_raw: RawSpreadsheet) -> None:
        self._good_raw = good_raw

    def fetch(self, ref: SpreadsheetRef) -> RawSpreadsheet:
        if ref.id == "bad":
            raise SheetsApiError("broken spreadsheet")
        return self._good_raw


def _make_service(
    source,
    parser: SpreadsheetParser,
    repository,
    holder: SnapshotHolder,
    state: RefreshState,
    now: datetime = FIXED_NOW,
) -> RefreshService:
    return RefreshService(
        source=source,
        spreadsheet_parser=parser,
        topic_builder=TopicsBuilder(),
        group_builder=GroupsBuilder(),
        milestone_builder=MilestonesBuilder(),
        repository=repository,
        holder=holder,
        state=state,
        clock=lambda: now,
    )


class TestRefreshSuccess:
    def test_builds_saves_and_publishes_snapshot(
        self,
        tmp_path: Path,
        fixtures_dir: Path,
        spreadsheet_parser: SpreadsheetParser,
    ) -> None:
        source = FixtureSource(
            _write_workbook(tmp_path / "raw.json", fixtures_dir)
        )
        repository = JsonSnapshotRepository(tmp_path / "cache")
        holder = SnapshotHolder()
        state = RefreshState()
        service = _make_service(source, spreadsheet_parser, repository, holder, state)

        state.try_start()
        service.run()

        snapshot = holder.get()
        assert snapshot is not None
        assert len(snapshot.topics) == 4
        assert len(snapshot.groups) == 1
        assert snapshot.groups[0].year == 2026
        assert set(snapshot.milestones) == {2026}
        assert snapshot.updated_at == FIXED_NOW

        status = state.status()
        assert status.status == "ok"
        assert status.record_count == 4
        assert status.updated_at == FIXED_NOW

        cache_path = tmp_path / "cache" / "snapshot.json"
        assert cache_path.is_file()
        payload = json.loads(cache_path.read_text(encoding="utf-8"))
        assert payload["schema_version"] == 2
        assert set(payload) == {
            "schema_version",
            "updated_at",
            "topics",
            "groups",
            "milestones",
        }
        assert repository.load() == snapshot

    def test_second_run_is_allowed_after_success(
        self,
        tmp_path: Path,
        fixtures_dir: Path,
        spreadsheet_parser: SpreadsheetParser,
    ) -> None:
        source = FixtureSource(
            _write_workbook(tmp_path / "raw.json", fixtures_dir)
        )
        holder = SnapshotHolder()
        state = RefreshState()
        service = _make_service(
            source,
            spreadsheet_parser,
            JsonSnapshotRepository(tmp_path / "cache"),
            holder,
            state,
        )
        service.run()

        state.try_start()
        service.run()

        assert state.status().status == "ok"


class TestRefreshFailure:
    def test_save_failure_keeps_previous_snapshot_and_file(
        self,
        tmp_path: Path,
        fixtures_dir: Path,
        spreadsheet_parser: SpreadsheetParser,
    ) -> None:
        source = FixtureSource(
            _write_workbook(tmp_path / "raw.json", fixtures_dir)
        )
        cache_dir = tmp_path / "cache"
        holder = SnapshotHolder()
        state = RefreshState()
        first_service = _make_service(
            source, spreadsheet_parser, JsonSnapshotRepository(cache_dir), holder, state
        )
        first_service.run()
        previous = holder.get()
        previous_bytes = (cache_dir / "snapshot.json").read_bytes()

        failing_repository = FailingRepository()
        failing_service = _make_service(
            source,
            spreadsheet_parser,
            failing_repository,
            holder,
            state,
            now=datetime(2027, 1, 1, tzinfo=timezone.utc),
        )

        state.try_start()
        with pytest.raises(SaveError):
            failing_service.run()

        assert failing_repository.saved is True
        assert holder.get() is previous
        assert (cache_dir / "snapshot.json").read_bytes() == previous_bytes
        status = state.status()
        assert status.status == "failed"
        assert status.record_count == 4
        assert status.updated_at == FIXED_NOW

        state.try_start()

    def test_spreadsheet_without_year_fails_without_cache(
        self,
        tmp_path: Path,
        fixtures_dir: Path,
        spreadsheet_parser: SpreadsheetParser,
    ) -> None:
        source = FixtureSource(
            _write_workbook(
                tmp_path / "raw.json",
                fixtures_dir,
                title="Без года",
            )
        )
        cache_dir = tmp_path / "cache"
        holder = SnapshotHolder()
        state = RefreshState()
        service = _make_service(
            source, spreadsheet_parser, JsonSnapshotRepository(cache_dir), holder, state
        )

        state.try_start()
        with pytest.raises(RuntimeError):
            service.run()

        assert holder.get() is None
        assert not (cache_dir / "snapshot.json").exists()
        status = state.status()
        assert status.status == "failed"
        assert status.record_count == 0
        assert status.updated_at is None

    def test_no_topics_fails_without_cache(
        self,
        tmp_path: Path,
        spreadsheet_parser: SpreadsheetParser,
    ) -> None:
        source = FixtureSource(
            _write_workbook(
                tmp_path / "raw.json",
                tmp_path,
                title="ТЕСТ 2026",
                sheets={"Неизвестный лист": [["значение"]]},
            )
        )
        cache_dir = tmp_path / "cache"
        holder = SnapshotHolder()
        state = RefreshState()
        service = _make_service(
            source, spreadsheet_parser, JsonSnapshotRepository(cache_dir), holder, state
        )

        state.try_start()
        with pytest.raises(RuntimeError):
            service.run()

        assert holder.get() is None
        assert not (cache_dir / "snapshot.json").exists()
        assert state.status().status == "failed"

    def test_rate_limit_is_not_swallowed(
        self,
        tmp_path: Path,
        spreadsheet_parser: SpreadsheetParser,
    ) -> None:
        holder = SnapshotHolder()
        state = RefreshState()
        service = _make_service(
            RateLimitSource(),
            spreadsheet_parser,
            JsonSnapshotRepository(tmp_path / "cache"),
            holder,
            state,
        )

        state.try_start()
        with pytest.raises(SheetsRateLimitError):
            service.run()

        assert holder.get() is None
        assert state.status().status == "failed"

    def test_broken_spreadsheet_is_skipped(
        self,
        tmp_path: Path,
        fixtures_dir: Path,
        spreadsheet_parser: SpreadsheetParser,
    ) -> None:
        ref = SpreadsheetRef(id="id-1", title="ТЕСТ 2026")
        good_raw = RawSpreadsheet(
            ref=ref, sheets=_fixture_sheets(fixtures_dir)
        )
        holder = SnapshotHolder()
        state = RefreshState()
        service = _make_service(
            PartialSource(good_raw),
            spreadsheet_parser,
            JsonSnapshotRepository(tmp_path / "cache"),
            holder,
            state,
        )

        state.try_start()
        service.run()

        snapshot = holder.get()
        assert snapshot is not None
        assert len(snapshot.topics) == 4

    def test_multiple_spreadsheets_without_year_are_skipped(
        self,
        tmp_path: Path,
        spreadsheet_parser: SpreadsheetParser,
    ) -> None:
        payload = {
            "id-1": {
                "title": "ТЕСТ",
                "sheets": {"Темы": [["Тема"], ["Тема А"]]},
            },
            "id-2": {
                "title": "ДРУГОЙ ТЕСТ",
                "sheets": {"Темы": [["Тема"], ["Тема Б"]]},
            },
        }
        fixture_path = tmp_path / "no_year.json"
        fixture_path.write_text(
            json.dumps(payload, ensure_ascii=False), encoding="utf-8"
        )
        holder = SnapshotHolder()
        state = RefreshState()
        service = _make_service(
            FixtureSource(fixture_path),
            spreadsheet_parser,
            JsonSnapshotRepository(tmp_path / "cache"),
            holder,
            state,
        )

        state.try_start()
        with pytest.raises(RuntimeError):
            service.run()

        assert holder.get() is None
        assert state.status().status == "failed"
        assert not (tmp_path / "cache" / "snapshot.json").exists()
