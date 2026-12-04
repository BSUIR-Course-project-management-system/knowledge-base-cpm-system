import logging
from pathlib import Path
from typing import Any

from google.auth.exceptions import GoogleAuthError
from google.oauth2 import service_account
from googleapiclient.discovery import build

from app.adapters.google.errors import translate
from app.adapters.google.merges import fill_merges
from app.core.exceptions import SheetsAuthorizationError
from app.domain.raw import RawSpreadsheet, SpreadsheetRef

logger = logging.getLogger(__name__)

SHEETS_SCOPES = ["https://www.googleapis.com/auth/drive"]
SPREADSHEET_MIME = "application/vnd.google-apps.spreadsheet"


def _quote_title(title: str) -> str:
    """Экранирует название листа для использования в диапазоне A1.

    :param title: Название листа.
    :type title: str
    :return: Название в одинарных кавычках с удвоенными внутренними кавычками.
    :rtype: str
    """
    return "'" + title.replace("'", "''") + "'"


class GoogleSheetsSource:
    """Источник таблиц из Google Drive и Google Sheets.

    :param credentials_path: Путь к JSON сервисного аккаунта.
    :param folder_id: Идентификатор папки Google Drive.
    :param num_retries: Число повторов запросов Google API.
    :raises SheetsAuthorizationError: если не удалось авторизоваться.
    """

    def __init__(
        self,
        credentials_path: str | Path,
        folder_id: str,
        num_retries: int = 3,
    ) -> None:
        self._folder_id = folder_id
        self._num_retries = num_retries

        logger.info("Авторизация в Google API")
        try:
            credentials = service_account.Credentials.from_service_account_file(
                str(credentials_path), scopes=SHEETS_SCOPES
            )
            self._drive_service = build(
                "drive", "v3", credentials=credentials, cache_discovery=False
            )
            self._sheets_service = build(
                "sheets", "v4", credentials=credentials, cache_discovery=False
            )
        except (OSError, ValueError, GoogleAuthError) as e:
            raise SheetsAuthorizationError(
                f"Ошибка авторизации в Google API: {e}"
            ) from e
        logger.info("Авторизация в Google API выполнена")

    def list_spreadsheets(self) -> list[SpreadsheetRef]:
        """Возвращает все неудалённые Google-таблицы из папки.

        :return: Ссылки на таблицы.
        :rtype: list[SpreadsheetRef]
        """
        query = (
            f"'{self._folder_id}' in parents "
            f"and mimeType='{SPREADSHEET_MIME}' and trashed=false"
        )
        refs: list[SpreadsheetRef] = []
        page_token: str | None = None

        while True:
            params: dict[str, Any] = {
                "q": query,
                "fields": "nextPageToken, files(id, name, modifiedTime)",
                "pageSize": 1000,
                "supportsAllDrives": True,
                "includeItemsFromAllDrives": True,
            }
            if page_token is not None:
                params["pageToken"] = page_token

            response = translate(
                self._drive_service.files().list(**params),
                f"Drive: список таблиц папки {self._folder_id}",
                self._num_retries,
            )
            refs.extend(
                SpreadsheetRef(
                    id=file["id"],
                    title=file["name"],
                    modified_time=file.get("modifiedTime"),
                )
                for file in response.get("files", [])
            )

            page_token = response.get("nextPageToken")
            if not page_token:
                break

        logger.info("Найдено таблиц: %d", len(refs))
        return refs

    def fetch(self, ref: SpreadsheetRef) -> RawSpreadsheet:
        """Выгружает все GRID-листы таблицы вместе с развёрнутыми merge-ячейками.

        :param ref: Ссылка на таблицу.
        :type ref: SpreadsheetRef
        :return: Сырые данные таблицы.
        :rtype: RawSpreadsheet
        """
        metadata = translate(
            self._sheets_service.spreadsheets().get(
                spreadsheetId=ref.id,
                fields="sheets(properties(title,sheetType),merges)",
                includeGridData=False,
            ),
            f"Sheets: метаданные {ref.id}",
            self._num_retries,
        )

        sheet_entries = [
            sheet
            for sheet in (metadata.get("sheets") or [])
            if sheet.get("properties", {}).get("sheetType", "GRID") == "GRID"
        ]
        if not sheet_entries:
            return RawSpreadsheet(ref=ref, sheets={})

        titles = [sheet["properties"]["title"] for sheet in sheet_entries]
        values_response = translate(
            self._sheets_service.spreadsheets()
            .values()
            .batchGet(
                spreadsheetId=ref.id,
                ranges=[_quote_title(title) for title in titles],
                valueRenderOption="FORMATTED_VALUE",
            ),
            f"Sheets: значения {ref.id}",
            self._num_retries,
        )

        sheets: dict[str, list[list]] = {}
        for sheet, value_range in zip(
            sheet_entries, values_response.get("valueRanges") or []
        ):
            title = sheet["properties"]["title"]
            rows = [list(row) for row in (value_range.get("values") or [])]
            sheets[title] = fill_merges(rows, sheet.get("merges") or [])

        logger.debug("Выгружена таблица %s, листов: %d", ref.id, len(sheets))
        return RawSpreadsheet(ref=ref, sheets=sheets)
