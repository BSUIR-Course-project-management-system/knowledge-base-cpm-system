import logging
from datetime import datetime
from pathlib import Path

from pydantic import ValidationError

from app.core.exceptions import LoadError
from app.domain.snapshot import Snapshot
from app.schemas import GroupOut, MilestoneScheduleOut, Season, TopicOut
from app.storage_module.loader import ILoader, JsonLoader
from app.storage_module.saver import ISaver, JsonSaver

logger = logging.getLogger(__name__)

SCHEMA_VERSION = 2
LEGACY_SCHEMA_VERSION = 1
SNAPSHOT_FILE = "snapshot.json"

_SEASON_KEYS: dict[str, Season | None] = {
    "spring": "spring",
    "autumn": "autumn",
    "unknown": None,
}


class JsonSnapshotRepository:
    """Хранит единственный снимок в ``CACHE_DIR/snapshot.json``.

    :param cache_dir: Каталог кэша.
    :type cache_dir: str | Path
    :param loader: Загрузчик JSON, по умолчанию :class:`JsonLoader`.
    :param saver: Сохранятель JSON, по умолчанию :class:`JsonSaver`.
    """

    def __init__(
        self,
        cache_dir: str | Path,
        loader: ILoader | None = None,
        saver: ISaver | None = None,
    ) -> None:
        self._path = Path(cache_dir) / SNAPSHOT_FILE
        self._loader = loader or JsonLoader()
        self._saver = saver or JsonSaver()

    def load(self) -> Snapshot | None:
        """Загружает снимок из кэша версии 1 или 2.

        :return: Валидный снимок или ``None``.
        :rtype: Snapshot | None
        """
        if not self._path.exists():
            return None

        try:
            payload = self._loader.load(str(self._path))
            return self._from_payload(payload)
        except (LoadError, ValidationError, ValueError, TypeError, KeyError):
            logger.warning("Кэш %s несовместим или повреждён", self._path)
            return None

    def save(self, snapshot: Snapshot) -> None:
        """Атомарно сохраняет снимок в кэш.

        :param snapshot: Новый снимок.
        :type snapshot: Snapshot
        :raises SaveError: если записать файл не удалось.
        """
        milestones = {
            str(year): {
                _season_key(season): schedule.model_dump(mode="json")
                for season, schedule in schedules.items()
            }
            for year, schedules in snapshot.milestones.items()
        }
        payload = {
            "schema_version": SCHEMA_VERSION,
            "updated_at": snapshot.updated_at.isoformat(),
            "topics": [
                topic.model_dump(mode="json") for topic in snapshot.topics
            ],
            "groups": [
                group.model_dump(mode="json") for group in snapshot.groups
            ],
            "milestones": milestones,
        }
        self._saver.save(str(self._path), payload)

    def _from_payload(self, payload: dict) -> Snapshot:
        """Восстанавливает снимок из корневого объекта JSON.

        :param payload: Корневой объект кэша.
        :type payload: dict
        :return: Восстановленный снимок.
        :rtype: Snapshot
        :raises ValueError: если структура кэша не соответствует формату.
        """
        schema_version = payload.get("schema_version")
        if schema_version not in (LEGACY_SCHEMA_VERSION, SCHEMA_VERSION):
            raise ValueError(
                f"Неизвестная версия кэша: {schema_version!r}"
            )

        updated_at_raw = payload.get("updated_at")
        if not isinstance(updated_at_raw, str):
            raise ValueError("В кэше отсутствует updated_at")
        updated_at = datetime.fromisoformat(
            updated_at_raw.replace("Z", "+00:00")
        )

        topics_payload = payload.get("topics")
        groups_payload = payload.get("groups")
        milestones_payload = payload.get("milestones")
        if not isinstance(topics_payload, list):
            raise ValueError("Поле topics должно быть списком")
        if not isinstance(groups_payload, list):
            raise ValueError("Поле groups должно быть списком")
        if not isinstance(milestones_payload, dict):
            raise ValueError("Поле milestones должно быть объектом")

        topics = tuple(
            TopicOut.model_validate(item) for item in topics_payload
        )
        groups = tuple(
            GroupOut.model_validate(item) for item in groups_payload
        )

        if schema_version == LEGACY_SCHEMA_VERSION:
            topics = tuple(
                topic.model_copy(update={"season": None}) for topic in topics
            )
            groups = tuple(
                group.model_copy(update={"season": None}) for group in groups
            )
            milestones = self._legacy_milestones(milestones_payload)
        else:
            milestones = self._seasonal_milestones(milestones_payload)

        return Snapshot(
            topics=topics,
            groups=groups,
            milestones=milestones,
            updated_at=updated_at,
        )

    @staticmethod
    def _legacy_milestones(
        payload: dict,
    ) -> dict[int, dict[Season | None, MilestoneScheduleOut]]:
        """Преобразует плоское расписание версии 1 в сезонную структуру."""
        milestones: dict[int, dict[Season | None, MilestoneScheduleOut]] = {}
        for year, schedule_payload in payload.items():
            schedule = MilestoneScheduleOut.model_validate(schedule_payload)
            milestones[int(year)] = {
                None: schedule.model_copy(update={"season": None})
            }
        return milestones

    @staticmethod
    def _seasonal_milestones(
        payload: dict,
    ) -> dict[int, dict[Season | None, MilestoneScheduleOut]]:
        """Читает сезонное расписание версии 2."""
        milestones: dict[int, dict[Season | None, MilestoneScheduleOut]] = {}
        for year, seasons_payload in payload.items():
            if not isinstance(seasons_payload, dict):
                raise ValueError("Расписание года должно быть объектом")
            schedules: dict[Season | None, MilestoneScheduleOut] = {}
            for season_key, schedule_payload in seasons_payload.items():
                if season_key not in _SEASON_KEYS:
                    raise ValueError(f"Неизвестный сезон: {season_key!r}")
                season = _SEASON_KEYS[season_key]
                schedule = MilestoneScheduleOut.model_validate(schedule_payload)
                schedules[season] = schedule.model_copy(
                    update={"season": season}
                )
            milestones[int(year)] = schedules
        return milestones


def _season_key(season: Season | None) -> str:
    """Возвращает ключ сезона для JSON-кэша."""
    return season if season is not None else "unknown"
