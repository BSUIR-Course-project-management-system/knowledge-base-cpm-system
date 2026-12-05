import importlib
import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.settings import get_settings

ENV_VARS = (
    "USE_STUB_STORAGE",
    "SOURCE_MODE",
    "FIXTURE_PATH",
    "CACHE_DIR",
    "REFRESH_ON_STARTUP",
    "CREDENTIALS_FILE",
    "GOOGLE_DRIVE_FOLDER_ID",
)


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _load_app(monkeypatch: pytest.MonkeyPatch, env: dict[str, str]):
    for name in ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()

    module = importlib.import_module("app.main")
    return importlib.reload(module).app


def _write_workbook(tmp_path: Path, fixtures_dir: Path) -> Path:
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
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return tmp_path

def _write_seasonal_workbook(tmp_path: Path, fixtures_dir: Path) -> Path:
    sheets = {
        "111102": json.loads(
            (fixtures_dir / "raw_group_111102.json").read_text(
                encoding="utf-8"
            )
        ),
        "Темы": json.loads(
            (fixtures_dir / "raw_topics.json").read_text(encoding="utf-8")
        ),
        "График опроцентов 2026": json.loads(
            (fixtures_dir / "raw_milestones.json").read_text(
                encoding="utf-8"
            )
        ),
    }
    payload = {
        "autumn-id": {
            "title": "КП 2026 Осень",
            "modified_time": None,
            "sheets": sheets,
        },
        "spring-id": {
            "title": "КП 2026 Весна",
            "modified_time": None,
            "sheets": sheets,
        },
    }
    path = tmp_path / "seasonal.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def _fixture_env(
    tmp_path: Path,
    fixture_path: Path,
    refresh_on_startup: bool = False,
) -> dict[str, str]:
    return {
        "USE_STUB_STORAGE": "false",
        "SOURCE_MODE": "fixture",
        "FIXTURE_PATH": str(fixture_path),
        "CACHE_DIR": str(tmp_path / "cache"),
        "REFRESH_ON_STARTUP": "true" if refresh_on_startup else "false",
        "LOG_LEVEL": "WARNING",
    }


class TestStubContract:
    def test_stub_endpoints(self, monkeypatch: pytest.MonkeyPatch) -> None:
        app = _load_app(
            monkeypatch,
            {
                "USE_STUB_STORAGE": "true",
                "LOG_LEVEL": "WARNING",
            },
        )

        with TestClient(app) as client:
            assert client.get("/health").status_code == 200
            assert client.get("/topics").status_code == 200
            assert client.get("/groups").status_code == 200
            assert (
                client.get("/schedule/milestones?year=2026").status_code == 200
            )
            assert client.get("/cache/status").json()["status"] == "started"

            response = client.post("/cache/refresh")
            assert response.status_code == 202
            assert client.get("/cache/status").json()["status"] == "ok"


class TestStorageContract:
    def test_503_before_snapshot_and_refresh_flow(
        self,
        tmp_path: Path,
        fixtures_dir: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        fixture_path = _write_workbook(tmp_path / "raw.json", fixtures_dir)
        app = _load_app(monkeypatch, _fixture_env(tmp_path, fixture_path))

        with TestClient(app) as client:
            assert client.get("/topics").status_code == 503
            assert (
                client.get("/schedule/milestones?year=2026").status_code == 503
            )

            response = client.post("/cache/refresh")
            assert response.status_code == 202

            status = client.get("/cache/status").json()
            assert status["status"] == "ok"
            assert status["record_count"] == 4

            topics = client.get("/topics?sort_by=title&reverse=true")
            assert topics.status_code == 200
            body = topics.json()
            assert body["total"] == 4
            assert body["items"]

            groups = client.get("/groups")
            assert groups.status_code == 200
            assert groups.json()[0]["year"] == 2026
            assert client.get("/groups/111102").status_code == 200
            assert client.get("/groups/000000").status_code == 404

            schedule = client.get("/schedule/milestones?year=2026")
            assert schedule.status_code == 200
            assert schedule.json()["milestones"]["milestone_1"]

    def test_refresh_conflict(
        self,
        tmp_path: Path,
        fixtures_dir: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        fixture_path = _write_workbook(tmp_path / "raw.json", fixtures_dir)
        app = _load_app(monkeypatch, _fixture_env(tmp_path, fixture_path))

        with TestClient(app) as client:
            storage = client.app.state.storage
            storage.try_start_refresh()

            response = client.post("/cache/refresh")

            assert response.status_code == 409
            storage.run_refresh()
            assert client.get("/cache/status").json()["status"] == "ok"

    def test_restart_uses_cache(
        self,
        tmp_path: Path,
        fixtures_dir: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        fixture_path = _write_workbook(tmp_path / "raw.json", fixtures_dir)
        app = _load_app(monkeypatch, _fixture_env(tmp_path, fixture_path))

        with TestClient(app) as client:
            assert client.post("/cache/refresh").status_code == 202
            assert client.get("/cache/status").json()["status"] == "ok"

        with TestClient(app) as client:
            status = client.get("/cache/status").json()
            assert status["status"] == "ok"
            assert status["record_count"] == 4
            assert client.get("/topics").status_code == 200

    def test_refresh_on_startup(
        self,
        tmp_path: Path,
        fixtures_dir: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        fixture_path = _write_workbook(tmp_path / "raw.json", fixtures_dir)
        app = _load_app(
            monkeypatch,
            _fixture_env(tmp_path, fixture_path, refresh_on_startup=True),
        )

        with TestClient(app) as client:
            deadline = time.monotonic() + 2.0
            status = "running"
            while time.monotonic() < deadline:
                status = client.get("/cache/status").json()["status"]
                if status == "ok":
                    break
                time.sleep(0.02)

            assert status == "ok"
            assert client.get("/topics").status_code == 200

    def test_season_filters_end_to_end(
        self,
        tmp_path: Path,
        fixtures_dir: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        fixture_path = _write_seasonal_workbook(tmp_path, fixtures_dir)
        app = _load_app(monkeypatch, _fixture_env(tmp_path, fixture_path))

        with TestClient(app) as client:
            assert client.post("/cache/refresh").status_code == 202

            all_topics = client.get("/topics?limit=100").json()
            spring = client.get("/topics?season=spring&limit=100").json()
            autumn = client.get("/topics?season=autumn&limit=100").json()
            assert all_topics["total"] == 8
            assert spring["total"] == 4
            assert autumn["total"] == 4
            assert all(item["season"] == "spring" for item in spring["items"])
            assert all(item["season"] == "autumn" for item in autumn["items"])

            groups = client.get("/groups").json()
            assert {group["season"] for group in groups} == {
                "autumn",
                "spring",
            }
            group = client.get("/groups/111102").json()
            assert group["season"] == "spring"

            autumn_schedule = client.get(
                "/schedule/milestones?year=2026&season=autumn"
            ).json()
            spring_schedule = client.get(
                "/schedule/milestones?year=2026&season=spring"
            ).json()
            assert autumn_schedule["season"] == "autumn"
            assert spring_schedule["season"] == "spring"
