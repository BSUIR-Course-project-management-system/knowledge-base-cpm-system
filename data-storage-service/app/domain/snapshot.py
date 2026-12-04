from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from types import MappingProxyType

from app.schemas import GroupOut, MilestoneScheduleOut, Season, TopicOut


@dataclass(frozen=True)
class Snapshot:
    """Неизменяемый снимок всех данных сервиса.

    После публикации снимок и его содержимое не изменяются: темы и группы
    хранятся в кортежах, а расписание — во вложенном неизменяемом отображении.

    :param topics: Все темы снимка.
    :param groups: Все группы всех лет и сезонов.
    :param milestones: Расписание ``{year: {season: schedule}}``.
    :param updated_at: Время формирования снимка в UTC.
    """

    topics: tuple[TopicOut, ...]
    groups: tuple[GroupOut, ...]
    milestones: Mapping[int, Mapping[Season | None, MilestoneScheduleOut]]
    updated_at: datetime

    def __post_init__(self) -> None:
        """Приводит вложенные коллекции к неизменяемому виду."""
        object.__setattr__(self, "topics", tuple(self.topics))
        object.__setattr__(self, "groups", tuple(self.groups))
        frozen_milestones = {
            year: MappingProxyType(dict(schedules))
            for year, schedules in self.milestones.items()
        }
        object.__setattr__(
            self, "milestones", MappingProxyType(frozen_milestones)
        )
