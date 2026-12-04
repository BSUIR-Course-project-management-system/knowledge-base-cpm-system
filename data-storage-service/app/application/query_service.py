import logging

from app.application.snapshot_holder import SnapshotHolder
from app.builders.common import normalize, season_order
from app.core.exceptions import CacheNotReadyError
from app.domain.snapshot import Snapshot
from app.schemas import (
    GroupOut,
    MilestoneOut,
    MilestoneScheduleOut,
    Season,
    TopicOut,
    TopicRequest,
)

logger = logging.getLogger(__name__)

MILESTONE_KEYS = ("milestone_1", "milestone_2", "milestone_3")


class QueryService:
    """Выполняет чтение, фильтрацию и сортировку по снимку.

    :param holder: Хранилище текущего снимка.
    :type holder: SnapshotHolder
    """

    def __init__(self, holder: SnapshotHolder) -> None:
        self._holder = holder

    def list_topics(
        self,
        params: TopicRequest,
        limit: int,
        offset: int,
    ) -> tuple[int, list[TopicOut]]:
        """Возвращает страницу тем.

        :param params: Фильтры и параметры сортировки.
        :type params: TopicRequest
        :param limit: Размер страницы.
        :type limit: int
        :param offset: Смещение страницы.
        :type offset: int
        :return: Общее число записей после фильтрации и элементы страницы.
        :rtype: tuple[int, list[TopicOut]]
        :raises CacheNotReadyError: если снимок ещё не опубликован.
        """
        snapshot = self._require_snapshot()
        filtered = [topic for topic in snapshot.topics if self._matches(topic, params)]
        ordered = self._sort_topics(filtered, params)
        return len(ordered), ordered[offset : offset + limit]

    def get_topic(self, topic_id: str) -> TopicOut | None:
        """Возвращает тему по идентификатору.

        :param topic_id: Строковый идентификатор темы.
        :type topic_id: str
        :return: Тема или ``None``.
        :rtype: TopicOut | None
        :raises CacheNotReadyError: если снимок ещё не опубликован.
        """
        snapshot = self._require_snapshot()
        return next(
            (topic for topic in snapshot.topics if topic.id == topic_id),
            None,
        )

    def get_milestones(
        self,
        year: int,
        examiner: str | None,
        season: Season | None = None,
    ) -> MilestoneScheduleOut:
        """Возвращает расписание за год и сезон.

        Если сезон не указан, выбирается последний известный сезон года;
        legacy-расписание без сезона возвращается только при отсутствии
        сезонных версий.

        :param year: Запрашиваемый год.
        :type year: int
        :param examiner: Подстрока ФИО проверяющего или ``None``.
        :type examiner: str | None
        :param season: Запрашиваемый сезон или ``None``.
        :type season: Season | None
        :return: Расписание с тремя ключами ``milestone_N``.
        :rtype: MilestoneScheduleOut
        :raises CacheNotReadyError: если снимок ещё не опубликован.
        """
        snapshot = self._require_snapshot()
        schedules = snapshot.milestones.get(year, {})
        selected_season = season
        schedule = schedules.get(season) if season is not None else None

        if season is None:
            known_seasons = [
                candidate for candidate in schedules if candidate is not None
            ]
            if known_seasons:
                selected_season = max(known_seasons, key=season_order)
                schedule = schedules.get(selected_season)
            else:
                selected_season = None
                schedule = schedules.get(None)

        examiner_normalized = normalize(examiner) if examiner is not None else None

        milestones: dict[str, list[MilestoneOut]] = {key: [] for key in MILESTONE_KEYS}
        if schedule is not None:
            for key in MILESTONE_KEYS:
                for milestone in schedule.milestones.get(key, []):
                    if examiner_normalized is None or examiner_normalized in normalize(
                        milestone.examiner
                    ):
                        milestones[key].append(milestone)

        return MilestoneScheduleOut(
            year=year,
            season=selected_season,
            milestones=milestones,
        )

    def list_groups(self) -> list[GroupOut]:
        """Возвращает все группы.

        :return: Группы, отсортированные по ``group_id``, году и сезону.
        :rtype: list[GroupOut]
        :raises CacheNotReadyError: если снимок ещё не опубликован.
        """
        snapshot = self._require_snapshot()
        return sorted(snapshot.groups, key=_group_sort_key)

    def get_group(self, group_id: str) -> GroupOut | None:
        """Возвращает группу последнего учебного периода.

        :param group_id: Идентификатор группы.
        :type group_id: str
        :return: Группа или ``None``.
        :rtype: GroupOut | None
        :raises CacheNotReadyError: если снимок ещё не опубликован.
        """
        snapshot = self._require_snapshot()
        matches = [group for group in snapshot.groups if group.group_id == group_id]
        if not matches:
            return None
        return max(
            matches,
            key=lambda group: (
                group.year is not None,
                group.year if group.year is not None else 0,
                group.season is not None,
                season_order(group.season),
            ),
        )

    def _require_snapshot(self) -> Snapshot:
        """Возвращает снимок или бросает ``CacheNotReadyError``."""
        snapshot = self._holder.get()
        if snapshot is None:
            raise CacheNotReadyError("Кэш ещё не загружен")
        return snapshot

    @staticmethod
    def _matches(topic: TopicOut, params: TopicRequest) -> bool:
        """Проверяет, проходит ли тема фильтры."""
        if params.year is not None and topic.year != params.year:
            return False
        if params.season is not None and topic.season != params.season:
            return False
        if params.is_used is not None and topic.is_used != params.is_used:
            return False
        if not _same_text(topic.curator, params.curator):
            return False
        if not _same_text(topic.examiner, params.examiner):
            return False
        return True

    @staticmethod
    def _sort_topics(
        topics: list[TopicOut],
        params: TopicRequest,
    ) -> list[TopicOut]:
        """Сортирует темы, сохраняя возрастание ID при равных ключах."""
        ordered = sorted(topics, key=lambda topic: int(topic.id))

        if params.sort_by is None:
            ordered.sort(key=lambda topic: int(topic.id), reverse=params.reverse)
            return ordered

        if params.sort_by == "grade":
            graded = [
                topic for topic in ordered if topic.rounded_final_grade is not None
            ]
            ungraded = [topic for topic in ordered if topic.rounded_final_grade is None]
            graded.sort(
                key=lambda topic: topic.rounded_final_grade,
                reverse=params.reverse,
            )
            return graded + ungraded

        keys = {
            "year": lambda topic: topic.year,
            "title": lambda topic: topic.topic.casefold(),
            "is_used": lambda topic: topic.is_used,
        }
        ordered.sort(key=keys[params.sort_by], reverse=params.reverse)
        return ordered


def _same_text(value: str | None, expected: str | None) -> bool:
    """Сравнивает строки после ``strip``, учитывая ``None`` как отсутствие фильтра."""
    if expected is None:
        return True
    return value is not None and value.strip() == expected.strip()


def _group_sort_key(group: GroupOut) -> tuple:
    """Ключ сортировки групп: group_id, год, сезон."""
    return (
        group.group_id,
        group.year is None,
        group.year if group.year is not None else 0,
        season_order(group.season),
    )
