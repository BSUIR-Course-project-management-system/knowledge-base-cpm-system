import logging
from pathlib import Path

from app.adapters.fixture_source import FixtureSource
from app.adapters.google.source import GoogleSheetsSource
from app.adapters.json_repository import JsonSnapshotRepository
from app.application.query_service import QueryService
from app.application.refresh_service import RefreshService
from app.application.refresh_state import RefreshState
from app.application.snapshot_holder import SnapshotHolder
from app.builders.groups import GroupsBuilder
from app.builders.milestones import MilestonesBuilder
from app.builders.topics import TopicsBuilder
from app.parsing.columns import ColumnMapper
from app.parsing.headers import HeaderBuilder
from app.parsing.registry import ParserRegistry, SpreadsheetParser
from app.parsing.sheet_parsers import (
    GroupSheetParser,
    MilestoneSheetParser,
    TopicsSheetParser,
)
from app.parsing.values import ValueConverter
from app.ports.source import SpreadsheetSource
from app.settings import Settings
from app.storage_module.loader import JsonLoader
from app.storage_module.storage import Storage, StorageInterface, StubStorage

logger = logging.getLogger(__name__)

MAPPINGS_DIR = Path(__file__).resolve().parent / "config" / "mappings"


def build_storage(settings: Settings) -> StorageInterface:
    """Собирает хранилище по настройкам.

    В режиме stub внешние зависимости и mappings не загружаются.
    Сетевой refresh внутри сборки не выполняется: при наличии валидного
    ``snapshot.json`` снимок только восстанавливается в памяти.

    :param settings: Настройки сервиса.
    :type settings: Settings
    :return: Готовое хранилище.
    :rtype: StorageInterface
    :raises SheetsAuthorizationError: при ошибке авторизации Google.
    :raises LoadError: при ошибке чтения mappings.
    """
    if settings.use_stub_storage:
        logger.info("Используется StubStorage")
        return StubStorage()

    loader = JsonLoader()
    column_mapping = loader.load(
        str(MAPPINGS_DIR / "column_mapping.json")
    )
    boolean_mapping = loader.load(
        str(MAPPINGS_DIR / "boolean_mapping.json")
    )

    header_builder = HeaderBuilder()
    column_mapper = ColumnMapper(column_mapping)
    value_converter = ValueConverter(boolean_mapping)
    registry = ParserRegistry(
        [
            GroupSheetParser(header_builder, column_mapper, value_converter),
            TopicsSheetParser(header_builder, column_mapper, value_converter),
            MilestoneSheetParser(header_builder, column_mapper),
        ]
    )
    spreadsheet_parser = SpreadsheetParser(registry)
    source = _build_source(settings)

    repository = JsonSnapshotRepository(settings.cache_dir)
    holder = SnapshotHolder()
    state = RefreshState()
    snapshot = repository.load()
    if snapshot is not None:
        holder.set(snapshot)
        state.restore_ok(
            record_count=len(snapshot.topics),
            updated_at=snapshot.updated_at,
        )
        logger.info("Снимок восстановлен из кэша, записей: %d", len(snapshot.topics))

    query = QueryService(holder)
    refresh = RefreshService(
        source=source,
        spreadsheet_parser=spreadsheet_parser,
        topic_builder=TopicsBuilder(),
        group_builder=GroupsBuilder(),
        milestone_builder=MilestonesBuilder(),
        repository=repository,
        holder=holder,
        state=state,
    )
    return Storage(query=query, refresh=refresh, state=state)


def _build_source(settings: Settings) -> SpreadsheetSource:
    """Создаёт источник данных по настройкам."""
    if settings.source_mode == "google":
        if (
            settings.credentials_file is None
            or settings.google_drive_folder_id is None
        ):
            raise ValueError(
                "Для SOURCE_MODE=google обязательны CREDENTIALS_FILE "
                "и GOOGLE_DRIVE_FOLDER_ID"
            )
        return GoogleSheetsSource(
            credentials_path=settings.credentials_file,
            folder_id=settings.google_drive_folder_id,
            num_retries=settings.sheets_num_retries,
        )

    if settings.fixture_path is None:
        raise ValueError("Для SOURCE_MODE=fixture обязателен FIXTURE_PATH")
    return FixtureSource(settings.fixture_path)
