from app.builders.topics import TopicsBuilder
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


def _group_sheet(records: list[dict]) -> ParsedSheet:
    return ParsedSheet(kind="group", title="111102", records=records)


def _topics_sheet(records: list[dict]) -> ParsedSheet:
    return ParsedSheet(kind="topics", title="Темы", records=records)


class TestTopicsBuilder:
    def test_maps_all_fields(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                [
                    _group_sheet(
                        [
                            {
                                "topic": "Тема А",
                                "description": "Описание",
                                "curator": "Куратор",
                                "examiner": "Проверяющий",
                                "date_defence": "01.06.2026",
                                "grades": {"rounded_final_grade": 9},
                                "technologies": "Python",
                            }
                        ]
                    )
                ],
            )
        ]

        topics = TopicsBuilder().build(parsed)

        assert len(topics) == 1
        topic = topics[0]
        assert topic.id == "1"
        assert topic.year == 2026
        assert topic.topic == "Тема А"
        assert topic.description == "Описание"
        assert topic.is_used is True
        assert topic.curator == "Куратор"
        assert topic.examiner == "Проверяющий"
        assert topic.date_defence == "01.06.2026"
        assert topic.rounded_final_grade == 9
        assert topic.technologies == "Python"

    def test_topic_from_topics_sheet_is_unused(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                [_topics_sheet([{"topic": "Свободная тема"}])],
            )
        ]

        topic = TopicsBuilder().build(parsed)[0]

        assert topic.is_used is False

    def test_used_and_unused_records_are_merged(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                [
                    _group_sheet(
                        [
                            {
                                "topic": "Тема А",
                                "curator": "Куратор из группы",
                            }
                        ]
                    ),
                    _topics_sheet(
                        [
                            {
                                "topic": "тема а",
                                "description": "Описание из тем",
                                "technologies": "Python",
                            }
                        ]
                    ),
                ],
            )
        ]

        topics = TopicsBuilder().build(parsed)

        assert len(topics) == 1
        topic = topics[0]
        assert topic.topic == "Тема А"
        assert topic.is_used is True
        assert topic.curator == "Куратор из группы"
        assert topic.description == "Описание из тем"
        assert topic.technologies == "Python"

    def test_two_unused_records_stay_unused(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                [
                    _topics_sheet(
                        [
                            {"topic": "Тема А", "curator": "Куратор"},
                            {"topic": "тема а", "description": "Описание"},
                        ]
                    )
                ],
            )
        ]

        topic = TopicsBuilder().build(parsed)[0]

        assert topic.is_used is False
        assert topic.curator == "Куратор"
        assert topic.description == "Описание"

    def test_deduplicates_by_year_and_normalized_topic(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                [
                    _topics_sheet(
                        [
                            {"topic": "  ЁЖИК  "},
                            {"topic": "ежик"},
                        ]
                    )
                ],
            )
        ]

        assert len(TopicsBuilder().build(parsed)) == 1

    def test_same_topic_in_different_years_is_kept(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                [_topics_sheet([{"topic": "Тема"}])],
            ),
            _spreadsheet(
                2025,
                "ТЕСТ 2025",
                [_topics_sheet([{"topic": "Тема"}])],
            ),
        ]

        topics = TopicsBuilder().build(parsed)

        assert [(topic.year, topic.id) for topic in topics] == [
            (2025, "1"),
            (2026, "2"),
        ]

    def test_sorts_by_year_then_normalized_topic_and_numbers_ids(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                [
                    _topics_sheet(
                        [
                            {"topic": "Яблоко"},
                            {"topic": "арбуз"},
                            {"topic": "Банан"},
                        ]
                    )
                ],
            )
        ]

        topics = TopicsBuilder().build(parsed)

        assert [topic.topic for topic in topics] == ["арбуз", "Банан", "Яблоко"]
        assert [topic.id for topic in topics] == ["1", "2", "3"]

    def test_skips_record_without_topic(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                [_topics_sheet([{"curator": "Куратор"}, {"topic": "Тема"}])],
            )
        ]

        topics = TopicsBuilder().build(parsed)

        assert [topic.topic for topic in topics] == ["Тема"]
        assert [topic.id for topic in topics] == ["1"]

    def test_skips_unsupported_year(self) -> None:
        parsed = [
            _spreadsheet(
                1800,
                "ТЕСТ 1800",
                [_topics_sheet([{"topic": "Тема"}])],
            )
        ]

        assert TopicsBuilder().build(parsed) == ()

    def test_falls_back_to_next_valid_grade(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                [
                    _topics_sheet(
                        [
                            {"topic": "Тема", "rounded_final_grade": "9.5"},
                            {"topic": "Тема", "rounded_final_grade": "8"},
                        ]
                    )
                ],
            )
        ]

        topic = TopicsBuilder().build(parsed)[0]

        assert topic.rounded_final_grade == 8

    def test_ignores_non_matching_sheet_kinds(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "ТЕСТ 2026",
                [
                    ParsedSheet(
                        kind="milestones",
                        title="График",
                        records={"milestone_1": [{"topic": "Не тема"}]},
                    )
                ],
            )
        ]

        assert TopicsBuilder().build(parsed) == ()

    def test_same_topic_in_different_seasons_is_kept(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "КП 2026 Осень",
                [_topics_sheet([{"topic": "Тема"}])],
                season="autumn",
            ),
            _spreadsheet(
                2026,
                "КП 2026 Весна",
                [_topics_sheet([{"topic": "Тема"}])],
                season="spring",
            ),
        ]

        topics = TopicsBuilder().build(parsed)

        assert [(topic.season, topic.id) for topic in topics] == [
            ("autumn", "1"),
            ("spring", "2"),
        ]

    def test_same_topic_in_one_season_is_deduplicated(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "КП 2026 Весна",
                [_topics_sheet([{"topic": "Тема"}, {"topic": "тема"}])],
                season="spring",
            )
        ]

        topics = TopicsBuilder().build(parsed)

        assert len(topics) == 1
        assert topics[0].season == "spring"

    def test_season_order_is_used_for_ids(self) -> None:
        parsed = [
            _spreadsheet(
                2026,
                "КП 2026 Весна",
                [_topics_sheet([{"topic": "А"}])],
                season="spring",
            ),
            _spreadsheet(
                2026,
                "КП 2026 Осень",
                [_topics_sheet([{"topic": "Б"}])],
                season="autumn",
            ),
        ]

        topics = TopicsBuilder().build(parsed)

        assert [(topic.season, topic.topic, topic.id) for topic in topics] == [
            ("autumn", "Б", "1"),
            ("spring", "А", "2"),
        ]

    def test_ids_do_not_depend_on_spreadsheet_order(self) -> None:
        spring = _spreadsheet(
            2026,
            "КП 2026 Весна",
            [_topics_sheet([{"topic": "Весенняя"}])],
            season="spring",
        )
        autumn = _spreadsheet(
            2026,
            "КП 2026 Осень",
            [_topics_sheet([{"topic": "Осенняя"}])],
            season="autumn",
        )

        first = TopicsBuilder().build([spring, autumn])
        second = TopicsBuilder().build([autumn, spring])

        assert first == second
        assert [topic.id for topic in first] == ["1", "2"]
