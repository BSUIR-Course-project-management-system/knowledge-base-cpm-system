import json
from pathlib import Path

import pytest

from app.adapters.fixture_source import FixtureSource
from app.core.exceptions import LoadError, SheetsNotFoundError
from app.domain.raw import RawSpreadsheet, SpreadsheetRef


def _write_fixture(path: Path, payload: object) -> Path:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


@pytest.fixture
def fixture_path(tmp_path: Path) -> Path:
    payload = {
        "id-1": {
            "title": "ТЕСТ 2026",
            "modified_time": "2026-01-01T00:00:00Z",
            "sheets": {
                "Темы": [["Тема", "Описание"], ["Тема ИИ", "Описание ИИ"]],
                "421602": [["ФИО"], ["Студент"]],
            },
        },
        "id-2": {
            "title": "ТЕСТ 2025",
            "sheets": {"Темы": [["Тема"], ["Другая тема"]]},
        },
    }
    return _write_fixture(tmp_path / "raw_dump.json", payload)


class TestListSpreadsheets:
    def test_returns_refs_in_file_order(self, fixture_path: Path) -> None:
        source = FixtureSource(fixture_path)

        refs = source.list_spreadsheets()

        assert refs == [
            SpreadsheetRef(
                id="id-1",
                title="ТЕСТ 2026",
                modified_time="2026-01-01T00:00:00Z",
            ),
            SpreadsheetRef(id="id-2", title="ТЕСТ 2025", modified_time=None),
        ]


class TestFetch:
    def test_returns_raw_spreadsheet(self, fixture_path: Path) -> None:
        source = FixtureSource(fixture_path)
        ref = source.list_spreadsheets()[0]

        result = source.fetch(ref)

        assert isinstance(result, RawSpreadsheet)
        assert result.ref is ref
        assert result.sheets == {
            "Темы": [["Тема", "Описание"], ["Тема ИИ", "Описание ИИ"]],
            "421602": [["ФИО"], ["Студент"]],
        }

    def test_returns_copy_of_rows(self, fixture_path: Path) -> None:
        source = FixtureSource(fixture_path)
        ref = source.list_spreadsheets()[0]

        first = source.fetch(ref)
        first.sheets["Темы"][1][0] = "Изменено"
        second = source.fetch(ref)

        assert second.sheets["Темы"][1][0] == "Тема ИИ"

    def test_unknown_spreadsheet_raises(self, fixture_path: Path) -> None:
        source = FixtureSource(fixture_path)
        ref = SpreadsheetRef(id="missing", title="Нет такой")

        with pytest.raises(SheetsNotFoundError):
            source.fetch(ref)


class TestValidation:
    def test_missing_file_raises_load_error(self, tmp_path: Path) -> None:
        source = FixtureSource(tmp_path / "missing.json")

        with pytest.raises(LoadError):
            source.list_spreadsheets()

    def test_invalid_json_raises_load_error(self, tmp_path: Path) -> None:
        path = tmp_path / "broken.json"
        path.write_text("{not json", encoding="utf-8")
        source = FixtureSource(path)

        with pytest.raises(LoadError):
            source.list_spreadsheets()

    def test_invalid_encoding_raises_load_error(self, tmp_path: Path) -> None:
        path = tmp_path / "broken.json"
        path.write_bytes(b"\xff\xfe{")
        source = FixtureSource(path)

        with pytest.raises(LoadError):
            source.list_spreadsheets()

    @pytest.mark.parametrize(
        "payload",
        [
            [],
            {"id": []},
            {"id": {"title": "ТЕСТ 2026"}},
            {"id": {"title": "ТЕСТ 2026", "sheets": []}},
            {"id": {"title": "ТЕСТ 2026", "sheets": {"Темы": [["ok"], "bad"]}}},
            {"id": {"title": "ТЕСТ 2026", "sheets": {}, "modified_time": 123}},
            {"id": {"sheets": {}}},
        ],
    )
    def test_invalid_structure_raises_load_error(
        self, tmp_path: Path, payload: object
    ) -> None:
        path = _write_fixture(tmp_path / "invalid.json", payload)
        source = FixtureSource(path)

        with pytest.raises(LoadError):
            source.list_spreadsheets()

    def test_loads_file_only_once(self, fixture_path: Path) -> None:
        source = FixtureSource(fixture_path)
        source.list_spreadsheets()
        fixture_path.unlink()

        assert source.list_spreadsheets() == [
            SpreadsheetRef(
                id="id-1",
                title="ТЕСТ 2026",
                modified_time="2026-01-01T00:00:00Z",
            ),
            SpreadsheetRef(id="id-2", title="ТЕСТ 2025", modified_time=None),
        ]
