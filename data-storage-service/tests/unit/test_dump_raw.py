import json
from pathlib import Path

from app.adapters.fixture_source import FixtureSource
from app.domain.raw import RawSpreadsheet, SpreadsheetRef
from scripts.dump_raw import dump_raw


class FakeSource:
    def __init__(self) -> None:
        self.refs = [
            SpreadsheetRef(id="id-1", title="ТЕСТ 2026", modified_time="t1")
        ]
        self.raw = {
            "id-1": RawSpreadsheet(
                ref=self.refs[0],
                sheets={"Темы": [["Тема", "Описание"], ["Тема ИИ", "Описание"]]},
            )
        }

    def list_spreadsheets(self) -> list[SpreadsheetRef]:
        return self.refs

    def fetch(self, ref: SpreadsheetRef) -> RawSpreadsheet:
        return self.raw[ref.id]


class TestDumpRaw:
    def test_writes_fixture_compatible_json(self, tmp_path: Path) -> None:
        output = tmp_path / "raw_dump.json"

        count = dump_raw(FakeSource(), output)

        assert count == 1
        text = output.read_text(encoding="utf-8")
        assert "Темы" in text
        payload = json.loads(text)
        assert payload == {
            "id-1": {
                "title": "ТЕСТ 2026",
                "modified_time": "t1",
                "sheets": {
                    "Темы": [["Тема", "Описание"], ["Тема ИИ", "Описание"]]
                },
            }
        }

        fixture = FixtureSource(output)
        ref = fixture.list_spreadsheets()[0]
        assert fixture.fetch(ref).sheets == payload["id-1"]["sheets"]

    def test_creates_parent_directory(self, tmp_path: Path) -> None:
        output = tmp_path / "nested" / "raw_dump.json"

        dump_raw(FakeSource(), output)

        assert output.is_file()
