import json
import logging
from pathlib import Path

from app.core.exceptions import LoadError, SheetsNotFoundError
from app.domain.raw import RawSpreadsheet, SpreadsheetRef

logger = logging.getLogger(__name__)


class FixtureSource:
    """Источник таблиц из локального JSON-дампа.

    Формат файла совпадает с ``RawSpreadsheet``::

        {
          "spreadsheet_id": {
            "title": "ТЕСТ 2026",
            "modified_time": null,
            "sheets": {"Темы": []}
          }
        }

    :param path: Путь к JSON-файлу с дампом.
    """

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)
        self._spreadsheets: dict[str, dict] | None = None

    def list_spreadsheets(self) -> list[SpreadsheetRef]:
        """Возвращает таблицы из fixture-файла.

        :return: Ссылки на таблицы в порядке следования в файле.
        :rtype: list[SpreadsheetRef]
        :raises LoadError: если файл отсутствует или имеет неверную структуру.
        """
        return [
            SpreadsheetRef(
                id=spreadsheet_id,
                title=entry["title"],
                modified_time=entry.get("modified_time"),
            )
            for spreadsheet_id, entry in self._load().items()
        ]

    def fetch(self, ref: SpreadsheetRef) -> RawSpreadsheet:
        """Возвращает листы таблицы из fixture-файла.

        Строки копируются, поэтому разбор не изменяет закэшированный fixture.

        :param ref: Ссылка на таблицу.
        :type ref: SpreadsheetRef
        :return: Сырые данные таблицы.
        :rtype: RawSpreadsheet
        :raises SheetsNotFoundError: если таблицы нет в fixture-файле.
        :raises LoadError: если fixture-файл отсутствует или повреждён.
        """
        entry = self._load().get(ref.id)
        if entry is None:
            raise SheetsNotFoundError(
                f"Таблица {ref.id} отсутствует в fixture-файле"
            )

        sheets = {
            title: [list(row) for row in rows]
            for title, rows in entry["sheets"].items()
        }
        return RawSpreadsheet(ref=ref, sheets=sheets)

    def _load(self) -> dict[str, dict]:
        """Загружает и валидирует fixture один раз.

        :return: Отображение ``spreadsheet_id -> описание таблицы``.
        :rtype: dict[str, dict]
        :raises LoadError: если файл отсутствует, повреждён или имеет неверную структуру.
        """
        if self._spreadsheets is not None:
            return self._spreadsheets

        logger.debug("Загрузка fixture %s", self._path)
        try:
            with self._path.open("r", encoding="utf-8") as stream:
                payload = json.load(stream)
        except FileNotFoundError as e:
            raise LoadError(f"Fixture не найден: {self._path}") from e
        except json.JSONDecodeError as e:
            raise LoadError(
                f"Некорректный JSON fixture: {self._path} "
                f"(строка {e.lineno}, столбец {e.colno})"
            ) from e
        except UnicodeDecodeError as e:
            raise LoadError(f"Ошибка кодировки fixture: {self._path}") from e
        except OSError as e:
            raise LoadError(f"Ошибка чтения fixture: {self._path}") from e

        if not isinstance(payload, dict):
            raise LoadError(f"Корень fixture должен быть объектом: {self._path}")

        spreadsheets: dict[str, dict] = {}
        for spreadsheet_id, entry in payload.items():
            if not isinstance(spreadsheet_id, str):
                raise LoadError("Идентификатор таблицы в fixture должен быть строкой")
            spreadsheets[spreadsheet_id] = self._validate_entry(spreadsheet_id, entry)

        self._spreadsheets = spreadsheets
        logger.info("Загружено таблиц из fixture: %d", len(spreadsheets))
        return spreadsheets

    def _validate_entry(self, spreadsheet_id: str, entry: object) -> dict:
        """Проверяет структуру одной таблицы в fixture.

        :param spreadsheet_id: Ключ таблицы.
        :type spreadsheet_id: str
        :param entry: Описание таблицы.
        :return: Проверенное описание таблицы.
        :rtype: dict
        :raises LoadError: если структура не соответствует формату.
        """
        if not isinstance(entry, dict):
            raise LoadError(f"Описание таблицы {spreadsheet_id} должно быть объектом")

        title = entry.get("title")
        if not isinstance(title, str):
            raise LoadError(f"У таблицы {spreadsheet_id} отсутствует title")

        modified_time = entry.get("modified_time")
        if modified_time is not None and not isinstance(modified_time, str):
            raise LoadError(
                f"modified_time таблицы {spreadsheet_id} должен быть строкой или null"
            )

        sheets = entry.get("sheets")
        if not isinstance(sheets, dict):
            raise LoadError(f"У таблицы {spreadsheet_id} отсутствует объект sheets")

        for sheet_title, rows in sheets.items():
            if not isinstance(sheet_title, str):
                raise LoadError(
                    f"Название листа таблицы {spreadsheet_id} должно быть строкой"
                )
            if not isinstance(rows, list) or not all(
                isinstance(row, list) for row in rows
            ):
                raise LoadError(
                    f"Лист {sheet_title} таблицы {spreadsheet_id} должен быть списком строк"
                )

        return entry
