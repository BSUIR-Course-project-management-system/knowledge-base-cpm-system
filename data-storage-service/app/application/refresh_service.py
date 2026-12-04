import logging
from collections.abc import Callable
from datetime import datetime, timezone

from app.application.refresh_state import RefreshState
from app.application.snapshot_holder import SnapshotHolder
from app.core.exceptions import SheetsError, SheetsRateLimitError
from app.domain.parsed import ParsedSpreadsheet
from app.domain.raw import RawSpreadsheet, SpreadsheetRef
from app.domain.snapshot import Snapshot
from app.parsing.registry import SpreadsheetParser
from app.ports.parsing import SnapshotBuilder
from app.ports.repository import SnapshotRepository
from app.ports.source import SpreadsheetSource
from app.schemas import GroupOut, MilestoneScheduleOut, Season, TopicOut

logger = logging.getLogger(__name__)


class RefreshService:
    """Выгружает, разбирает и публикует новый снимок данных.

    :param source: Источник таблиц.
    :param spreadsheet_parser: Парсер таблиц.
    :param topic_builder: Билдер тем.
    :param group_builder: Билдер групп.
    :param milestone_builder: Билдер расписания.
    :param repository: Хранилище снимка.
    :param holder: Публикатор снимка в памяти.
    :param state: Состояние обновления.
    :param clock: Функция текущего времени в UTC.
    """

    def __init__(
        self,
        source: SpreadsheetSource,
        spreadsheet_parser: SpreadsheetParser,
        topic_builder: SnapshotBuilder[tuple[TopicOut, ...]],
        group_builder: SnapshotBuilder[tuple[GroupOut, ...]],
        milestone_builder: SnapshotBuilder[
            dict[int, dict[Season | None, MilestoneScheduleOut]]
        ],
        repository: SnapshotRepository,
        holder: SnapshotHolder,
        state: RefreshState,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._source = source
        self._parser = spreadsheet_parser
        self._topic_builder = topic_builder
        self._group_builder = group_builder
        self._milestone_builder = milestone_builder
        self._repository = repository
        self._holder = holder
        self._state = state
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def run(self) -> None:
        """Выполняет полное обновление снимка.

        Снимок сохраняется в репозиторий и публикуется в памяти только после
        успешной сборки. При любой ошибке старый снимок и файл кэша остаются
        неизменными.

        :raises Exception: любая ошибка обновления повторно выбрасывается
            после перевода состояния в ``failed``.
        """
        try:
            parsed = self._load_parsed_spreadsheets()
            if not parsed:
                raise RuntimeError("Не удалось получить ни одной пригодной таблицы")

            topics = self._topic_builder.build(parsed)
            if not topics:
                raise RuntimeError("Не удалось построить ни одной темы")

            groups = self._group_builder.build(parsed)
            milestones = self._milestone_builder.build(parsed)
            snapshot = Snapshot(
                topics=topics,
                groups=groups,
                milestones=milestones,
                updated_at=self._clock(),
            )

            self._repository.save(snapshot)
            self._holder.set(snapshot)
            self._state.finish_ok(
                record_count=len(snapshot.topics),
                updated_at=snapshot.updated_at,
            )
        except Exception:
            self._state.finish_failed()
            logger.exception("Обновление данных завершилось ошибкой")
            raise
        finally:
            self._state.release_running()

    def _load_parsed_spreadsheets(self) -> list[ParsedSpreadsheet]:
        """Загружает и разбирает таблицы в детерминированном порядке."""
        refs = sorted(
            self._source.list_spreadsheets(),
            key=lambda ref: (ref.title, ref.id),
        )
        parsed: list[ParsedSpreadsheet] = []

        for ref in refs:
            raw = self._fetch_or_skip(ref)
            if raw is None:
                continue
            result = self._parser.parse(raw)
            if result is not None:
                parsed.append(result)

        return parsed

    def _fetch_or_skip(self, ref: SpreadsheetRef) -> RawSpreadsheet | None:
        """Выгружает таблицу, пропуская ожидаемые ошибки источника."""
        try:
            return self._source.fetch(ref)
        except SheetsRateLimitError:
            raise
        except SheetsError as e:
            logger.warning(
                "Таблица %s (%s) пропущена: %s", ref.title, ref.id, e
            )
            return None
