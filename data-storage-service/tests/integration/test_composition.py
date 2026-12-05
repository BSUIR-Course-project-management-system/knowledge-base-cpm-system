import json
from pathlib import Path

import pytest

from app.composition import build_storage
from app.core.exceptions import CacheNotReadyError, LoadError
from app.schemas import TopicRequest
from app.settings import Settings
from app.storage_module.storage import Storage, StubStorage


def _write_workbook(path: Path, fixtures_dir: Path) -> Path:
    payload = {
        "id-1": {
            "title": "ТЕСТ 2026",
            "modified_time": None,
            "sheets": {
                "111102": json.loads(
                    (fixtures_dir / "raw_group_111102.json").read_text(
                        encoding="utf-8"
                    )
                ),
                "Темы": json.loads(
                    (fixtures_dir / "raw_topics.json").read_text(
                        encoding="utf-8"
                    )
                ),
                "График опроцентов 2026": json.loads(
                    (fixtures_dir / "raw_milestones.json").read_text(
                        encoding="utf-8"
                    )
                ),
            },
        }
    }
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def _fixture_settings(
    tmp_path: Path,
    fixture_path: Path,
    refresh_on_startup: bool = False,
) -> Settings:
    return Settings(
        _env_file=None,
        source_mode="fixture",
        fixture_path=fixture_path,
        cache_dir=tmp_path / "cache",
        refresh_on_startup=refresh_on_startup,
        use_stub_storage=False,
    )


class TestStubComposition:
    def test_stub_does_not_require_source_settings(self) -> None:
        settings = Settings(_env_file=None, use_stub_storage=True)

        storage = build_storage(settings)

        assert isinstance(storage, StubStorage)
        assert storage.refresh_status().status == "started"
        total, items = storage.list_topics(TopicRequest(), limit=10, offset=0)
        assert total > 0
        assert items
        assert storage.get_topic(items[0].id) is not None

    def test_stub_milestones_have_three_keys(self) -> None:
        storage = build_storage(Settings(_env_file=None, use_stub_storage=True))

        schedule = storage.get_milestones(2026, None)

        assert set(schedule.milestones) == {
            "milestone_1",
            "milestone_2",
            "milestone_3",
        }


class TestFixtureComposition:
    def test_without_cache_reads_raise_and_cache_is_not_created(
        self,
        tmp_path: Path,
        fixtures_dir: Path,
    ) -> None:
        source_path = _write_workbook(tmp_path / "raw.json", fixtures_dir)
        settings = _fixture_settings(tmp_path, source_path)

        storage = build_storage(settings)

        assert isinstance(storage, Storage)
        assert storage.refresh_status().status == "started"
        with pytest.raises(CacheNotReadyError):
            storage.list_topics(TopicRequest(), limit=10, offset=0)
        assert not (tmp_path / "cache" / "snapshot.json").exists()

    def test_refresh_and_restart_from_cache(
        self,
        tmp_path: Path,
        fixtures_dir: Path,
    ) -> None:
        source_path = _write_workbook(tmp_path / "raw.json", fixtures_dir)
        settings = _fixture_settings(tmp_path, source_path)

        storage = build_storage(settings)
        storage.try_start_refresh()
        storage.run_refresh()

        status = storage.refresh_status()
        assert status.status == "ok"
        assert status.record_count == 4
        assert (tmp_path / "cache" / "snapshot.json").is_file()

        restarted = build_storage(settings)
        restarted_status = restarted.refresh_status()
        assert restarted_status.status == "ok"
        assert restarted_status.record_count == 4
        total, items = restarted.list_topics(
            TopicRequest(sort_by="title"), limit=10, offset=0
        )
        assert total == 4
        assert items
        groups = restarted.list_groups()
        assert groups[0].year == 2026
        milestones = restarted.get_milestones(2026, None)
        assert milestones.milestones["milestone_1"]

    def test_missing_fixture_fails_on_refresh(
        self,
        tmp_path: Path,
    ) -> None:
        settings = _fixture_settings(tmp_path, tmp_path / "missing.json")
        storage = build_storage(settings)

        storage.try_start_refresh()
        with pytest.raises(LoadError):
            storage.run_refresh()

        assert storage.refresh_status().status == "failed"
