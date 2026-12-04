from dataclasses import dataclass
from typing import Literal

from app.schemas import Season


@dataclass
class ParsedSheet:
    """Результат разбора одного листа.

    :param kind: Тип листа: группа, темы или график опроцентовок.
    :param title: Название листа; для группового листа это ``group_id``.
    :param records: Записи листа. Для групп и тем — список словарей,
        для графика — словарь ``{milestone_N: [словари]}``.
    """

    kind: Literal["group", "topics", "milestones"]
    title: str
    records: list[dict] | dict[str, list[dict]]


@dataclass
class ParsedSpreadsheet:
    """Результат разбора одной Google-таблицы.

    :param year: Год, извлечённый из названия таблицы.
    :param title: Название таблицы.
    :param sheets: Разобранные листы таблицы.
    :param season: Сезон из названия таблицы или ``None`` для legacy-данных.
    """

    year: int
    title: str
    sheets: list[ParsedSheet]
    season: Season | None = None
