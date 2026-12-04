import logging
from collections.abc import Sequence

from pydantic import ValidationError

from app.builders.common import clean_str, find_first, season_order, to_int
from app.domain.parsed import ParsedSpreadsheet
from app.schemas import GroupOut, Season, StudentOut

logger = logging.getLogger(__name__)


class GroupsBuilder:
    """Собирает группы и студентов по всем годам."""

    def build(self, parsed: Sequence[ParsedSpreadsheet]) -> tuple[GroupOut, ...]:
        """Строит группы снимка.

        Группы разных лет и сезонов не объединяются. Для одинаковой тройки
        ``(year, season, group_id)`` остаётся первая группа в детерминированном
        порядке входных таблиц.

        :param parsed: Разобранные таблицы в детерминированном порядке.
        :type parsed: Sequence[ParsedSpreadsheet]
        :return: Группы, отсортированные по ``group_id``, году и сезону.
        :rtype: tuple[GroupOut, ...]
        """
        groups: dict[tuple[int, Season | None, str], GroupOut] = {}

        for spreadsheet in parsed:
            for sheet in spreadsheet.sheets:
                if sheet.kind != "group":
                    continue
                if not isinstance(sheet.records, list):
                    continue

                students: list[StudentOut] = []
                for row_index, row in enumerate(sheet.records, start=1):
                    if not isinstance(row, dict):
                        continue
                    student = self._build_student(row, row_index, spreadsheet.title)
                    if student is not None:
                        students.append(student)

                if not students:
                    logger.warning(
                        "Группа %s за %s год пропущена: нет корректных студентов",
                        sheet.title,
                        spreadsheet.year,
                    )
                    continue

                students.sort(key=lambda student: student.number)
                key = (spreadsheet.year, spreadsheet.season, sheet.title)
                if key in groups:
                    logger.warning(
                        "Дубликат группы %s за %s год пропущен",
                        sheet.title,
                        spreadsheet.year,
                    )
                    continue

                try:
                    groups[key] = GroupOut(
                        group_id=sheet.title,
                        year=spreadsheet.year,
                        season=spreadsheet.season,
                        students=students,
                    )
                except ValidationError:
                    logger.warning(
                        "Группа %s за %s год пропущена из-за некорректных данных",
                        sheet.title,
                        spreadsheet.year,
                    )

        ordered = sorted(
            groups.values(),
            key=lambda group: (
                group.group_id,
                group.year is None,
                group.year if group.year is not None else 0,
                season_order(group.season),
            ),
        )
        return tuple(ordered)

    def _build_student(
        self,
        row: dict,
        row_index: int,
        spreadsheet_title: str,
    ) -> StudentOut | None:
        """Строит студента из строки группового листа.

        :param row: Вложенная запись строки.
        :type row: dict
        :param row_index: Порядковый номер строки для резервной нумерации.
        :type row_index: int
        :param spreadsheet_title: Название таблицы для сообщения об ошибке.
        :type spreadsheet_title: str
        :return: Студент или ``None``, если запись некорректна.
        :rtype: StudentOut | None
        """
        name = clean_str(find_first(row, "student"))
        if name is None:
            logger.warning(
                "Строка без имени студента пропущена в таблице %s",
                spreadsheet_title,
            )
            return None

        number = to_int(find_first(row, "numb"))
        if number is None:
            number = row_index

        accepted = find_first(row, "is_topic_accepted")
        is_topic_accepted = accepted if isinstance(accepted, bool) else False

        curatorship = find_first(row, "curatorship")
        curator_note = None
        curator_penalty_point = None
        if isinstance(curatorship, dict):
            curator_note = clean_str(find_first(curatorship, "note"))
            curator_penalty_point = to_int(
                find_first(curatorship, "penalty_point")
            )

        try:
            return StudentOut(
                number=number,
                name=name,
                topic_title=clean_str(find_first(row, "topic")),
                topic_comment=clean_str(find_first(row, "topic_comment")),
                is_topic_accepted=is_topic_accepted,
                curator=clean_str(find_first(row, "curator")),
                examiner=clean_str(find_first(row, "examiner")),
                curator_note=curator_note,
                curator_penalty_point=curator_penalty_point,
            )
        except ValidationError:
            logger.warning(
                "Запись студента пропущена из-за некорректных данных в таблице %s",
                spreadsheet_title,
            )
            return None
