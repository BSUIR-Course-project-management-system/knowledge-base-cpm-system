from app.builders.groups import GroupsBuilder
from app.domain.parsed import ParsedSheet, ParsedSpreadsheet
from app.schemas import Season


def _spreadsheet(
    year: int,
    title: str,
    sheets: list[ParsedSheet],
    season: Season | None = None,
) -> ParsedSpreadsheet:
    return ParsedSpreadsheet(
        year=year, title=title, sheets=sheets, season=season
    )


def _group_sheet(title: str, records: list[dict]) -> ParsedSheet:
    return ParsedSheet(kind="group", title=title, records=records)


class TestGroupsBuilder:
    def test_maps_all_fields(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                [
                    _group_sheet(
                        "111102",
                        [
                            {
                                "numb": 2,
                                "student": "Студент",
                                "topic": "Тема",
                                "topic_comment": "Комментарий",
                                "is_topic_accepted": True,
                                "curator": "Куратор",
                                "examiner": "Проверяющий",
                                "curatorship": {
                                    "note": "Заметка куратора",
                                    "penalty_point": 3,
                                },
                                "note": "Другое примечание",
                            }
                        ],
                    )
                ],
            )
        ]

        groups = GroupsBuilder().build(parsed)

        assert len(groups) == 1
        group = groups[0]
        assert group.group_id == "111102"
        assert group.year == 2026
        student = group.students[0]
        assert student.number == 2
        assert student.name == "Студент"
        assert student.topic_title == "Тема"
        assert student.topic_comment == "Комментарий"
        assert student.is_topic_accepted is True
        assert student.curator == "Куратор"
        assert student.examiner == "Проверяющий"
        assert student.curator_note == "Заметка куратора"
        assert student.curator_penalty_point == 3

    def test_curator_fields_come_only_from_curatorship_branch(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                [
                    _group_sheet(
                        "111102",
                        [
                            {
                                "student": "Студент",
                                "note": "Не брать",
                                "penalty_point": 5,
                            }
                        ],
                    )
                ],
            )
        ]

        student = GroupsBuilder().build(parsed)[0].students[0]

        assert student.curator_note is None
        assert student.curator_penalty_point is None

    def test_number_falls_back_to_row_index(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                [
                    _group_sheet(
                        "111102",
                        [
                            {"student": "Первый"},
                            {"student": "Второй", "numb": "10"},
                            {"student": "Третий"},
                        ],
                    )
                ],
            )
        ]

        students = GroupsBuilder().build(parsed)[0].students

        assert [(student.name, student.number) for student in students] == [
            ("Первый", 1),
            ("Третий", 3),
            ("Второй", 10),
        ]

    def test_students_are_sorted_by_number(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                [
                    _group_sheet(
                        "111102",
                        [
                            {"student": "Второй", "numb": 2},
                            {"student": "Первый", "numb": 1},
                        ],
                    )
                ],
            )
        ]

        students = GroupsBuilder().build(parsed)[0].students

        assert [student.name for student in students] == ["Первый", "Второй"]

    def test_keeps_same_group_in_all_years(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                [_group_sheet("111102", [{"student": "Новый"}])],
            ),
            _spreadsheet(
                2025,
                "ТЕСТ 2025",
                [_group_sheet("111102", [{"student": "Старый"}])],
            ),
        ]

        groups = GroupsBuilder().build(parsed)

        assert [(group.group_id, group.year) for group in groups] == [
            ("111102", 2025),
            ("111102", 2026),
        ]
        assert groups[0].students[0].name == "Старый"
        assert groups[1].students[0].name == "Новый"

    def test_groups_are_sorted_by_group_id_then_year(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                [
                    _group_sheet("111103", [{"student": "А"}]),
                    _group_sheet("111102", [{"student": "Б"}]),
                ],
            ),
            _spreadsheet(
                2025,
                "ТЕСТ 2025",
                [_group_sheet("111102", [{"student": "В"}])],
            ),
        ]

        groups = GroupsBuilder().build(parsed)

        assert [(group.group_id, group.year) for group in groups] == [
            ("111102", 2025),
            ("111102", 2026),
            ("111103", 2026),
        ]

    def test_duplicate_group_in_same_year_keeps_first(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                [
                    _group_sheet("111102", [{"student": "Первый"}]),
                    _group_sheet("111102", [{"student": "Второй"}]),
                ],
            )
        ]

        groups = GroupsBuilder().build(parsed)

        assert len(groups) == 1
        assert groups[0].students[0].name == "Первый"

    def test_rows_without_name_are_skipped(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                [
                    _group_sheet(
                        "111102",
                        [
                            {"numb": 1},
                            {"student": "Студент"},
                        ],
                    )
                ],
            )
        ]

        students = GroupsBuilder().build(parsed)[0].students

        assert [student.name for student in students] == ["Студент"]
        assert [student.number for student in students] == [2]

    def test_group_without_students_is_skipped(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                [_group_sheet("111102", [{"numb": 1}])],
            )
        ]

        assert GroupsBuilder().build(parsed) == ()

    def test_non_bool_acceptance_defaults_to_false(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                [
                    _group_sheet(
                        "111102",
                        [{"student": "Студент", "is_topic_accepted": "да"}],
                    )
                ],
            )
        ]

        student = GroupsBuilder().build(parsed)[0].students[0]

        assert student.is_topic_accepted is False

    def test_same_group_in_different_seasons_is_kept(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "КП 2026 Осень",
                [_group_sheet("111102", [{"student": "Осенний"}])],
                season="autumn",
            ),
            _spreadsheet(
                2026,
                "КП 2026 Весна",
                [_group_sheet("111102", [{"student": "Весенний"}])],
                season="spring",
            ),
        ]

        groups = GroupsBuilder().build(parsed)

        assert [(group.group_id, group.year, group.season) for group in groups] == [
            ("111102", 2026, "autumn"),
            ("111102", 2026, "spring"),
        ]
        assert [group.students[0].name for group in groups] == [
            "Осенний",
            "Весенний",
        ]

    def test_groups_are_sorted_by_season_order(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "КП 2026 Весна",
                [_group_sheet("111102", [{"student": "А"}])],
                season="spring",
            ),
            _spreadsheet(
                2026,
                "КП 2026 Осень",
                [_group_sheet("111102", [{"student": "Б"}])],
                season="autumn",
            ),
        ]

        groups = GroupsBuilder().build(parsed)

        assert [group.season for group in groups] == ["autumn", "spring"]
