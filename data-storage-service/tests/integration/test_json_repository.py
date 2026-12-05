import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.adapters.json_repository import SCHEMA_VERSION, JsonSnapshotRepository
from app.core.exceptions import SaveError
from app.domain.snapshot import Snapshot
from app.schemas import (
    GroupOut,
    MilestoneOut,
    MilestoneScheduleOut,
    StudentOut,
    TopicOut,
)
from app.storage_module.saver import ISaver, JsonSaver

UPDATED_AT = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)


def _snapshot() -> Snapshot:
    return Snapshot(
        topics=(
            TopicOut(
                id="1",
                year=2026,
                topic="Тема",
                is_used=True,
                curator="Куратор",
                rounded_final_grade=9,
            ),
        ),
        groups=(
            GroupOut(
                group_id="111102",
                year=2026,
                students=[StudentOut(number=1, name="Студент")],
            ),
        ),
        milestones={
            2026: {
                None: MilestoneScheduleOut(
                    year=2026,
                    milestones={
                        "milestone_1": [
                            MilestoneOut(
                                id="1",
                                examiner="Иванов",
                                topic_title="Тема",
                                start=datetime(2026, 4, 9, 10, 0),
                                end=datetime(2026, 4, 9, 10, 30),
                                hold_format="очно",
                            )
                        ],
                        "milestone_2": [],
                        "milestone_3": [],
                    },
                )
            }
        },
        updated_at=UPDATED_AT,
    )


class FailingSaver(ISaver):
    def save(self, file_path: str, data: dict) -> None:
        raise SaveError("write failed")


class TestJsonSnapshotRepository:
    def test_missing_cache_returns_none(self, tmp_path: Path) -> None:
        repository = JsonSnapshotRepository(tmp_path)

        assert repository.load() is None

    def test_save_and_load_roundtrip(self, tmp_path: Path) -> None:
        repository = JsonSnapshotRepository(tmp_path)
        snapshot = _snapshot()

        repository.save(snapshot)

        path = tmp_path / "snapshot.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert payload["schema_version"] == SCHEMA_VERSION
        assert payload["updated_at"] == "2026-12-02T12:00:00+00:00"
        assert payload["milestones"].keys() == {"2026"}
        assert payload["milestones"]["2026"].keys() == {"unknown"}
        assert not (tmp_path / "topics.json").exists()
        assert not (tmp_path / "groups.json").exists()
        assert not (tmp_path / "milestones.json").exists()
        assert not (tmp_path / "meta.json").exists()

        loaded = repository.load()
        assert loaded == snapshot

    def test_loads_zulu_timestamp(self, tmp_path: Path) -> None:
        repository = JsonSnapshotRepository(tmp_path)
        repository.save(_snapshot())
        path = tmp_path / "snapshot.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["updated_at"] = "2026-12-02T12:00:00Z"
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

        loaded = repository.load()

        assert loaded is not None
        assert loaded.updated_at == UPDATED_AT

    def test_corrupted_json_returns_none(self, tmp_path: Path) -> None:
        path = tmp_path / "snapshot.json"
        path.write_text("{not json", encoding="utf-8")

        assert JsonSnapshotRepository(tmp_path).load() is None

    def test_unknown_schema_version_returns_none(self, tmp_path: Path) -> None:
        repository = JsonSnapshotRepository(tmp_path)
        repository.save(_snapshot())
        path = tmp_path / "snapshot.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["schema_version"] = SCHEMA_VERSION + 1
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

        assert repository.load() is None

    def test_invalid_topic_returns_none(self, tmp_path: Path) -> None:
        repository = JsonSnapshotRepository(tmp_path)
        repository.save(_snapshot())
        path = tmp_path / "snapshot.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["topics"][0]["year"] = 1800
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

        assert repository.load() is None

    def test_partial_payload_returns_none(self, tmp_path: Path) -> None:
        repository = JsonSnapshotRepository(tmp_path)
        repository.save(_snapshot())
        path = tmp_path / "snapshot.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        del payload["groups"]
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

        assert repository.load() is None

    def test_non_object_root_returns_none(self, tmp_path: Path) -> None:
        path = tmp_path / "snapshot.json"
        path.write_text("[]", encoding="utf-8")

        assert JsonSnapshotRepository(tmp_path).load() is None

    def test_save_failure_keeps_previous_file(self, tmp_path: Path) -> None:
        JsonSnapshotRepository(tmp_path).save(_snapshot())
        path = tmp_path / "snapshot.json"
        previous_bytes = path.read_bytes()

        repository = JsonSnapshotRepository(tmp_path, saver=FailingSaver())
        changed = _snapshot()
        changed.topics[0].topic = "Другая тема"

        with pytest.raises(SaveError):
            repository.save(changed)

        assert path.read_bytes() == previous_bytes
        assert JsonSnapshotRepository(tmp_path).load() == _snapshot()

    def test_v2_roundtrip_keeps_all_seasons(self, tmp_path: Path) -> None:
        schedules = {
            season: MilestoneScheduleOut(year=2026, season=season)
            for season in ("autumn", "spring", None)
        }
        snapshot = Snapshot(
            topics=(
                TopicOut(
                    id="1",
                    year=2026,
                    season="spring",
                    topic="Тема",
                ),
            ),
            groups=(
                GroupOut(
                    group_id="111102",
                    year=2026,
                    season="autumn",
                    students=[],
                ),
            ),
            milestones={2026: schedules},
            updated_at=UPDATED_AT,
        )
        repository = JsonSnapshotRepository(tmp_path)

        repository.save(snapshot)

        payload = json.loads(
            (tmp_path / "snapshot.json").read_text(encoding="utf-8")
        )
        assert payload["schema_version"] == 2
        assert payload["milestones"]["2026"].keys() == {
            "autumn",
            "spring",
            "unknown",
        }
        loaded = repository.load()
        assert loaded == snapshot
        assert loaded is not None
        assert set(loaded.milestones[2026]) == {"autumn", "spring", None}

    def test_v1_cache_loads_as_legacy(self, tmp_path: Path) -> None:
        repository = JsonSnapshotRepository(tmp_path)
        repository.save(_snapshot())
        path = tmp_path / "snapshot.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["schema_version"] = 1
        for topic in payload["topics"]:
            topic.pop("season", None)
        for group in payload["groups"]:
            group.pop("season", None)
        payload["milestones"] = {
            year: seasons["unknown"]
            for year, seasons in payload["milestones"].items()
        }
        for schedule in payload["milestones"].values():
            schedule.pop("season", None)
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

        loaded = repository.load()

        assert loaded is not None
        assert loaded.topics[0].season is None
        assert loaded.groups[0].season is None
        assert loaded.topics[0].id == "1"
        assert loaded.milestones[2026][None].season is None
        assert loaded == _snapshot()
