import inspect
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import get_type_hints

import pytest

from app.domain.parsed import ParsedSpreadsheet
from app.domain.raw import RawSpreadsheet, SpreadsheetRef
from app.domain.snapshot import Snapshot
from app.ports.parsing import SheetParser, SnapshotBuilder
from app.ports.repository import SnapshotRepository
from app.ports.source import SpreadsheetSource

SERVICE_ROOT = Path(__file__).resolve().parents[2]


class TestSourcePort:
    def test_list_spreadsheets_signature(self) -> None:
        hints = get_type_hints(SpreadsheetSource.list_spreadsheets)

        assert hints["return"] == list[SpreadsheetRef]

    def test_fetch_signature(self) -> None:
        hints = get_type_hints(SpreadsheetSource.fetch)

        assert hints["ref"] is SpreadsheetRef
        assert hints["return"] is RawSpreadsheet


class TestRepositoryPort:
    def test_load_returns_optional_snapshot(self) -> None:
        hints = get_type_hints(SnapshotRepository.load)

        assert hints["return"] == (Snapshot | None)

    def test_save_accepts_snapshot(self) -> None:
        hints = get_type_hints(SnapshotRepository.save)

        assert hints["snapshot"] is Snapshot
        assert hints.get("return") is type(None)


class TestSheetParserPort:
    def test_parse_accepts_title_and_rows(self) -> None:
        parameters = list(inspect.signature(SheetParser.parse).parameters)
        hints = get_type_hints(SheetParser.parse)

        assert parameters == ["self", "sheet_title", "raw"]
        assert hints["sheet_title"] is str
        assert hints["raw"] == list[list]

    def test_supports_accepts_title(self) -> None:
        hints = get_type_hints(SheetParser.supports)

        assert hints["sheet_title"] is str
        assert hints["return"] is bool


class TestSnapshotBuilderPort:
    def test_build_accepts_sequence_of_parsed_spreadsheets(self) -> None:
        parameters = list(inspect.signature(SnapshotBuilder.build).parameters)
        hints = get_type_hints(SnapshotBuilder.build)

        assert parameters == ["self", "parsed"]
        assert hints["parsed"] == Sequence[ParsedSpreadsheet]


@pytest.mark.parametrize(
    "module",
    [
        "app.domain.raw",
        "app.domain.parsed",
        "app.domain.snapshot",
        "app.ports.source",
        "app.ports.repository",
        "app.ports.parsing",
    ],
)
def test_module_imports_standalone(module: str) -> None:
    result = subprocess.run(
        [sys.executable, "-c", f"import {module}"],
        cwd=SERVICE_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
