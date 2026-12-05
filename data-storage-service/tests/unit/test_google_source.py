from unittest.mock import MagicMock, patch

import pytest
from google.auth.exceptions import GoogleAuthError

from app.adapters.google.source import GoogleSheetsSource, _quote_title
from app.core.exceptions import SheetsAuthorizationError
from app.domain.raw import RawSpreadsheet, SpreadsheetRef


@pytest.fixture
def google_services():
    drive = MagicMock(name="drive-service")
    sheets = MagicMock(name="sheets-service")
    with (
        patch(
            "app.adapters.google.source.build", side_effect=[drive, sheets]
        ) as build_patch,
        patch(
            "app.adapters.google.source.service_account.Credentials.from_service_account_file",
            return_value=MagicMock(name="credentials"),
        ) as credentials_patch,
    ):
        yield drive, sheets, build_patch, credentials_patch


class TestQuoteTitle:
    def test_wraps_title_in_quotes(self) -> None:
        assert _quote_title("Темы") == "'Темы'"

    def test_doubles_internal_quotes(self) -> None:
        assert _quote_title("О'Брайен") == "'О''Брайен'"


class TestAuthorization:
    def test_uses_service_account_with_drive_scope(
        self, google_services
    ) -> None:
        _, _, build_patch, credentials_patch = google_services

        GoogleSheetsSource("credentials.json", "folder-id", 7)

        credentials_patch.assert_called_once()
        call = credentials_patch.call_args
        assert call.args[0] == "credentials.json"
        assert call.kwargs["scopes"] == ["https://www.googleapis.com/auth/drive"]
        assert build_patch.call_count == 2
        assert build_patch.call_args_list[0].args == ("drive", "v3")
        assert build_patch.call_args_list[1].args == ("sheets", "v4")
        for build_call in build_patch.call_args_list:
            assert build_call.kwargs["cache_discovery"] is False

    def test_wraps_authorization_error(self) -> None:
        with (
            patch(
                "app.adapters.google.source.service_account.Credentials.from_service_account_file",
                side_effect=GoogleAuthError("bad credentials"),
            ),
            patch("app.adapters.google.source.build"),
        ):
            with pytest.raises(SheetsAuthorizationError):
                GoogleSheetsSource("credentials.json", "folder-id")

    def test_wraps_missing_credentials_file(self) -> None:
        with (
            patch(
                "app.adapters.google.source.service_account.Credentials.from_service_account_file",
                side_effect=OSError("missing"),
            ),
            patch("app.adapters.google.source.build"),
        ):
            with pytest.raises(SheetsAuthorizationError):
                GoogleSheetsSource("credentials.json", "folder-id")


class TestListSpreadsheets:
    def test_returns_all_pages(self, google_services) -> None:
        drive, _, _, _ = google_services
        execute = drive.files.return_value.list.return_value.execute
        execute.side_effect = [
            {
                "files": [
                    {"id": "id-1", "name": "ТЕСТ 2026", "modifiedTime": "t1"},
                    {"id": "id-2", "name": "ТЕСТ 2025"},
                ],
                "nextPageToken": "page-2",
            },
            {
                "files": [{"id": "id-3", "name": "Без года"}],
                "nextPageToken": None,
            },
        ]
        source = GoogleSheetsSource("credentials.json", "folder-id", 5)

        refs = source.list_spreadsheets()

        assert refs == [
            SpreadsheetRef(id="id-1", title="ТЕСТ 2026", modified_time="t1"),
            SpreadsheetRef(id="id-2", title="ТЕСТ 2025", modified_time=None),
            SpreadsheetRef(id="id-3", title="Без года", modified_time=None),
        ]
        first_call = drive.files.return_value.list.call_args_list[0].kwargs
        assert "'folder-id' in parents" in first_call["q"]
        assert "mimeType='application/vnd.google-apps.spreadsheet'" in first_call["q"]
        assert "trashed=false" in first_call["q"]
        assert first_call["fields"] == "nextPageToken, files(id, name, modifiedTime)"
        assert first_call["supportsAllDrives"] is True
        assert first_call["includeItemsFromAllDrives"] is True
        assert first_call["pageSize"] == 1000
        assert "pageToken" not in first_call
        assert drive.files.return_value.list.call_args_list[1].kwargs["pageToken"] == "page-2"
        assert execute.call_args_list[0].kwargs == {"num_retries": 5}
        assert execute.call_args_list[1].kwargs == {"num_retries": 5}

    def test_returns_empty_list(self, google_services) -> None:
        drive, _, _, _ = google_services
        drive.files.return_value.list.return_value.execute.return_value = {
            "files": [],
            "nextPageToken": None,
        }
        source = GoogleSheetsSource("credentials.json", "folder-id")

        assert source.list_spreadsheets() == []


class TestFetch:
    def test_returns_raw_spreadsheet_with_expanded_merges(
        self, google_services
    ) -> None:
        _, sheets, _, _ = google_services
        metadata = {
            "sheets": [
                {
                    "properties": {"title": "Темы", "sheetType": "GRID"},
                    "merges": [
                        {
                            "startRowIndex": 0,
                            "endRowIndex": 2,
                            "startColumnIndex": 0,
                            "endColumnIndex": 2,
                        }
                    ],
                },
                {
                    "properties": {"title": "Диаграмма", "sheetType": "OBJECT"},
                },
                {
                    "properties": {"title": "О'Брайен", "sheetType": "GRID"},
                },
            ]
        }
        values = {
            "valueRanges": [
                {"values": [["A", ""], ["B", "C"]]},
                {"values": [["D"]]},
            ]
        }
        spreadsheets = sheets.spreadsheets.return_value
        spreadsheets.get.return_value.execute.return_value = metadata
        spreadsheets.values.return_value.batchGet.return_value.execute.return_value = values
        source = GoogleSheetsSource("credentials.json", "folder-id", 3)
        ref = SpreadsheetRef(id="spreadsheet-id", title="ТЕСТ 2026")

        result = source.fetch(ref)

        assert isinstance(result, RawSpreadsheet)
        assert result.ref is ref
        assert result.sheets == {
            "Темы": [["A", "A"], ["A", "A"]],
            "О'Брайен": [["D"]],
        }

        get_call = spreadsheets.get.call_args.kwargs
        assert get_call["spreadsheetId"] == "spreadsheet-id"
        assert get_call["fields"] == "sheets(properties(title,sheetType),merges)"
        assert get_call["includeGridData"] is False

        batch_call = spreadsheets.values.return_value.batchGet.call_args.kwargs
        assert batch_call["spreadsheetId"] == "spreadsheet-id"
        assert batch_call["ranges"] == ["'Темы'", "'О''Брайен'"]
        assert batch_call["valueRenderOption"] == "FORMATTED_VALUE"

    def test_returns_empty_sheets_when_no_grid_sheets(
        self, google_services
    ) -> None:
        _, sheets, _, _ = google_services
        sheets.spreadsheets.return_value.get.return_value.execute.return_value = {
            "sheets": [{"properties": {"title": "Диаграмма", "sheetType": "OBJECT"}}]
        }
        source = GoogleSheetsSource("credentials.json", "folder-id")
        ref = SpreadsheetRef(id="spreadsheet-id", title="ТЕСТ 2026")

        result = source.fetch(ref)

        assert result == RawSpreadsheet(ref=ref, sheets={})
        sheets.spreadsheets.return_value.values.return_value.batchGet.assert_not_called()
