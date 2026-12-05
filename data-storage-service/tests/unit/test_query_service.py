from datetime import datetime, timezone

import pytest

from app.application.query_service import QueryService
from app.application.snapshot_holder import SnapshotHolder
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


def make_topic(
    topic_id: str,
    year: int = 2026,
    title: str = "Тема",
    grade: int | None = None,
    is_used: bool = False,
    curator: str | None = None,
    examiner: str | None = None,
    season: Season | None = None,
) -> TopicOut:
    return TopicOut(
        id=topic_id,
        year=year,
        season=season,
        topic=title,
        is_used=is_used,
        curator=curator,
        examiner=examiner,
        rounded_final_grade=grade,
    )


def make_snapshot(
    topics: tuple[TopicOut, ...] = (),
    groups: tuple[GroupOut, ...] = (),
    milestones: dict[int, dict[Season | None, MilestoneScheduleOut]] | None = None,
) -> Snapshot:
    return Snapshot(
        topics=topics,
        groups=groups,
        milestones=milestones or {},
        updated_at=datetime(2026, 12, 2, tzinfo=timezone.utc),
    )


def make_service(snapshot: Snapshot | None) -> QueryService:
    holder = SnapshotHolder()
    if snapshot is not None:
        holder.set(snapshot)
    return QueryService(holder)


SORT_TOPICS = (
    make_topic("1", 2026, "бета", grade=5, is_used=False),
    make_topic("2", 2025, "Альфа", grade=9, is_used=True),
    make_topic("3", 2026, "гамма", grade=None, is_used=False),
    make_topic("4", 2025, "Дельта", grade=5, is_used=True),
)


class TestCacheNotReady:
    def test_all_reads_require_snapshot(self) -> None:
        service = make_service(None)

        with pytest.raises(CacheNotReadyError):
            service.list_topics(TopicRequest(), limit=10, offset=0)
        with pytest.raises(CacheNotReadyError):
            service.get_topic("1")
        with pytest.raises(CacheNotReadyError):
            service.get_milestones(2026, None)
        with pytest.raises(CacheNotReadyError):
            service.list_groups()
        with pytest.raises(CacheNotReadyError):
            service.get_group("111102")


class TestFilters:
    def test_combines_filters_with_and(self) -> None:
        snapshot = make_snapshot(
            topics=(
                make_topic("1", 2026, "A", is_used=True, curator="Куратор"),
                make_topic("2", 2026, "B", is_used=False, curator="Куратор"),
                make_topic("3", 2025, "C", is_used=True, curator="Куратор"),
                make_topic("4", 2026, "D", is_used=True, curator="Другой"),
            )
        )
        service = make_service(snapshot)

        total, items = service.list_topics(
            TopicRequest(year=2026, is_used=True, curator="Куратор"),
            limit=10,
            offset=0,
        )

        assert total == 1
        assert [topic.id for topic in items] == ["1"]

    def test_missing_filter_means_no_filter(self) -> None:
        service = make_service(make_snapshot(topics=SORT_TOPICS))

        total, _ = service.list_topics(TopicRequest(), limit=10, offset=0)

        assert total == 4

    def test_text_filters_are_stripped(self) -> None:
        service = make_service(
            make_snapshot(
                topics=(
                    make_topic("1", curator="Куратор", examiner="Проверяющий"),
                )
            )
        )

        total, items = service.list_topics(
            TopicRequest(curator="  Куратор  ", examiner=" Проверяющий "),
            limit=10,
            offset=0,
        )

        assert total == 1
        assert items[0].id == "1"

    def test_text_filters_are_case_sensitive(self) -> None:
        service = make_service(
            make_snapshot(topics=(make_topic("1", curator="Куратор"),))
        )

        total, _ = service.list_topics(
            TopicRequest(curator="куратор"),
            limit=10,
            offset=0,
        )

        assert total == 0


@pytest.mark.parametrize(
    ("sort_by", "reverse", "expected"),
    [
        (None, False, ["1", "2", "3", "4"]),
        (None, True, ["4", "3", "2", "1"]),
        ("grade", False, ["1", "4", "2", "3"]),
        ("grade", True, ["2", "1", "4", "3"]),
        ("year", False, ["2", "4", "1", "3"]),
        ("year", True, ["1", "3", "2", "4"]),
        ("title", False, ["2", "1", "3", "4"]),
        ("title", True, ["4", "3", "1", "2"]),
        ("is_used", False, ["1", "3", "2", "4"]),
        ("is_used", True, ["2", "4", "1", "3"]),
    ],
)
def test_sort_matrix(
    sort_by: str | None,
    reverse: bool,
    expected: list[str],
) -> None:
    service = make_service(make_snapshot(topics=SORT_TOPICS))

    _, items = service.list_topics(
        TopicRequest(sort_by=sort_by, reverse=reverse),
        limit=10,
        offset=0,
    )

    assert [topic.id for topic in items] == expected


def test_grade_ties_keep_id_ascending():
    service = make_service(make_snapshot(topics=SORT_TOPICS))

    _, items = service.list_topics(
        TopicRequest(sort_by="grade", reverse=True),
        limit=10,
        offset=0,
    )

    assert [topic.id for topic in items] == ["2", "1", "4", "3"]


def test_equal_main_keys_keep_id_ascending_in_both_directions():
    topics = (
        make_topic("3", 2026, "тема"),
        make_topic("1", 2026, "Тема"),
        make_topic("2", 2026, "ТЕМА"),
    )
    service = make_service(make_snapshot(topics=topics))

    for reverse in (False, True):
        _, by_year = service.list_topics(
            TopicRequest(sort_by="year", reverse=reverse),
            limit=10,
            offset=0,
        )
        _, by_title = service.list_topics(
            TopicRequest(sort_by="title", reverse=reverse),
            limit=10,
            offset=0,
        )
        assert [topic.id for topic in by_year] == ["1", "2", "3"]
        assert [topic.id for topic in by_title] == ["1", "2", "3"]


class TestPagination:
    def test_total_is_count_before_slice(self) -> None:
        service = make_service(make_snapshot(topics=SORT_TOPICS))

        total, items = service.list_topics(TopicRequest(), limit=2, offset=1)

        assert total == 4
        assert [topic.id for topic in items] == ["2", "3"]

    def test_offset_beyond_total(self) -> None:
        service = make_service(make_snapshot(topics=SORT_TOPICS))

        total, items = service.list_topics(TopicRequest(), limit=10, offset=100)

        assert total == 4
        assert items == []


class TestGetTopic:
    def test_found_and_missing(self) -> None:
        service = make_service(make_snapshot(topics=SORT_TOPICS))

        assert service.get_topic("2").topic == "Альфа"
        assert service.get_topic("missing") is None


class TestGroups:
    def test_list_groups_sorted_by_id_and_year(self) -> None:
        groups = (
            GroupOut(group_id="111103", year=2026, students=[]),
            GroupOut(group_id="111102", year=2026, students=[]),
            GroupOut(group_id="111102", year=2025, students=[]),
        )
        service = make_service(make_snapshot(groups=groups))

        result = service.list_groups()

        assert [(group.group_id, group.year) for group in result] == [
            ("111102", 2025),
            ("111102", 2026),
            ("111103", 2026),
        ]

    def test_get_group_returns_latest_year(self) -> None:
        groups = (
            GroupOut(group_id="111102", year=2025, students=[]),
            GroupOut(group_id="111102", year=2026, students=[]),
        )
        service = make_service(make_snapshot(groups=groups))

        group = service.get_group("111102")

        assert group is not None
        assert group.year == 2026

    def test_get_group_falls_back_to_only_record_without_year(self) -> None:
        service = make_service(
            make_snapshot(groups=(GroupOut(group_id="111102"),))
        )

        group = service.get_group("111102")

        assert group is not None
        assert group.year is None

    def test_get_group_missing(self) -> None:
        service = make_service(make_snapshot())

        assert service.get_group("missing") is None


class TestMilestones:
    def test_missing_year_returns_three_empty_keys(self) -> None:
        service = make_service(make_snapshot())

        schedule = service.get_milestones(2026, None)

        assert schedule.year == 2026
        assert schedule.milestones == {
            "milestone_1": [],
            "milestone_2": [],
            "milestone_3": [],
        }

    def test_filters_examiner_case_insensitively(self) -> None:
        milestones = {
            "milestone_1": [
                MilestoneOut(
                    id="1",
                    examiner="Иванова Н. В.",
                    topic_title="Тема 1",
                    start=datetime(2026, 4, 9, 10, 0),
                    end=datetime(2026, 4, 9, 10, 30),
                    hold_format="очно",
                ),
                MilestoneOut(
                    id="2",
                    examiner="Петров П. П.",
                    topic_title="Тема 2",
                    start=datetime(2026, 4, 9, 11, 0),
                    end=datetime(2026, 4, 9, 11, 30),
                    hold_format="очно",
                ),
            ],
            "milestone_2": [],
            "milestone_3": [],
        }
        service = make_service(
            make_snapshot(
                milestones={
                    2026: {
                        None: MilestoneScheduleOut(
                            year=2026, milestones=milestones
                        )
                    }
                }
            )
        )

        schedule = service.get_milestones(2026, "пЁтров")

        assert schedule.year == 2026
        assert [item.id for item in schedule.milestones["milestone_1"]] == ["2"]

    def test_filter_does_not_mutate_snapshot(self) -> None:
        milestone = MilestoneOut(
            id="1",
            examiner="Иванов",
            topic_title="Тема",
            start=datetime(2026, 4, 9, 10, 0),
            end=datetime(2026, 4, 9, 10, 30),
            hold_format="очно",
        )
        schedule = MilestoneScheduleOut(
            year=2026,
            milestones={
                "milestone_1": [milestone],
                "milestone_2": [],
                "milestone_3": [],
            },
        )
        snapshot = make_snapshot(milestones={2026: {None: schedule}})
        service = make_service(snapshot)

        service.get_milestones(2026, "Петров")

        assert snapshot.milestones[2026][None].milestones["milestone_1"] == [
            milestone
        ]


def _schedule(
    season: Season | None,
    examiner: str = "Иванов",
    topic: str = "Тема",
) -> MilestoneScheduleOut:
    return MilestoneScheduleOut(
        year=2026,
        season=season,
        milestones={
            "milestone_1": [
                MilestoneOut(
                    id="1",
                    examiner=examiner,
                    topic_title=topic,
                    start=datetime(2026, 4, 9, 10, 0),
                    end=datetime(2026, 4, 9, 10, 30),
                    hold_format="очно",
                )
            ],
            "milestone_2": [],
            "milestone_3": [],
        },
    )


class TestSeasonBehaviour:
    def test_topics_season_filter(self) -> None:
        snapshot = make_snapshot(
            topics=(
                make_topic("1", season="autumn", examiner="Иванов"),
                make_topic("2", season="spring", examiner="Иванов"),
                make_topic("3", season=None, examiner="Иванов"),
            )
        )
        service = make_service(snapshot)

        _, autumn = service.list_topics(
            TopicRequest(season="autumn"), limit=10, offset=0
        )
        _, all_topics = service.list_topics(TopicRequest(), limit=10, offset=0)
        _, combined = service.list_topics(
            TopicRequest(season="spring", examiner="Иванов"),
            limit=10,
            offset=0,
        )

        assert [topic.id for topic in autumn] == ["1"]
        assert [topic.id for topic in all_topics] == ["1", "2", "3"]
        assert [topic.id for topic in combined] == ["2"]

    def test_get_group_prefers_spring_over_autumn(self) -> None:
        snapshot = make_snapshot(
            groups=(
                GroupOut(group_id="111102", year=2026, season=None),
                GroupOut(group_id="111102", year=2026, season="autumn"),
                GroupOut(group_id="111102", year=2026, season="spring"),
            )
        )

        group = make_service(snapshot).get_group("111102")

        assert group is not None
        assert group.season == "spring"

    def test_get_group_prefers_known_season_over_legacy(self) -> None:
        snapshot = make_snapshot(
            groups=(
                GroupOut(group_id="111102", year=2026, season=None),
                GroupOut(group_id="111102", year=2026, season="autumn"),
            )
        )

        group = make_service(snapshot).get_group("111102")

        assert group is not None
        assert group.season == "autumn"

    def test_get_milestones_exact_season(self) -> None:
        snapshot = make_snapshot(
            milestones={
                2026: {
                    "autumn": _schedule("autumn", topic="Осенняя"),
                    "spring": _schedule("spring", topic="Весенняя"),
                }
            }
        )
        service = make_service(snapshot)

        autumn = service.get_milestones(2026, None, "autumn")
        spring = service.get_milestones(2026, None, "spring")

        assert autumn.season == "autumn"
        assert spring.season == "spring"
        assert autumn.milestones["milestone_1"][0].topic_title == "Осенняя"
        assert spring.milestones["milestone_1"][0].topic_title == "Весенняя"

    def test_get_milestones_without_season_returns_latest_known(self) -> None:
        snapshot = make_snapshot(
            milestones={
                2026: {
                    "autumn": _schedule("autumn", topic="Осенняя"),
                    "spring": _schedule("spring", topic="Весенняя"),
                    None: _schedule(None, topic="Legacy"),
                }
            }
        )

        schedule = make_service(snapshot).get_milestones(2026, None)

        assert schedule.season == "spring"
        assert schedule.milestones["milestone_1"][0].topic_title == "Весенняя"

    def test_get_milestones_returns_legacy_when_only_option(self) -> None:
        snapshot = make_snapshot(
            milestones={2026: {None: _schedule(None, topic="Legacy")}}
        )

        schedule = make_service(snapshot).get_milestones(2026, None)

        assert schedule.season is None
        assert schedule.milestones["milestone_1"][0].topic_title == "Legacy"

    def test_get_milestones_missing_period_returns_empty(self) -> None:
        snapshot = make_snapshot(
            milestones={2026: {"autumn": _schedule("autumn")}}
        )

        schedule = make_service(snapshot).get_milestones(2026, None, "spring")

        assert schedule.year == 2026
        assert schedule.season == "spring"
        assert schedule.milestones == {
            "milestone_1": [],
            "milestone_2": [],
            "milestone_3": [],
        }

    def test_get_milestones_season_and_examiner_filter(self) -> None:
        snapshot = make_snapshot(
            milestones={
                2026: {
                    "spring": _schedule("spring", examiner="Петров"),
                }
            }
        )

        found = make_service(snapshot).get_milestones(2026, "петров", "spring")
        missing = make_service(snapshot).get_milestones(
            2026, "Иванов", "spring"
        )

        assert found.milestones["milestone_1"]
        assert missing.milestones["milestone_1"] == []
