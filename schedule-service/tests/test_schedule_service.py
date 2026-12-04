import asyncio
from datetime import date, datetime

import pytest
from fastapi import HTTPException

from app.utils import is_work_day, parse_from_json
from tests.conftest import schedule_payload, schedule_schema


def generate(service, schema):
    return asyncio.run(service.generate_schedule(schema))


class TestWorkDay:
    def test_weekend_is_not_work_day(self):
        assert is_work_day(date(2027, 3, 6)) is False

    def test_public_holiday_is_not_work_day(self):
        assert is_work_day(date(2027, 1, 1)) is False

    def test_regular_weekday_is_work_day(self):
        assert is_work_day(date(2027, 3, 2)) is True


class TestParseFromJson:
    def test_extracts_milestone_intervals(self):
        data = {
            "milestone_1": [
                {"day": "01.03.2027", "time": {"start": "15:00", "end": "16:30"}}
            ],
            "group": [{"day": "02.03.2027", "time": {"start": "10:00", "end": "11:00"}}],
        }

        result = parse_from_json(data)

        assert result == [
            (datetime(2027, 3, 1, 15, 0), datetime(2027, 3, 1, 16, 30))
        ]

    def test_skips_interval_without_time(self):
        data = {
            "milestone_1": [
                {"day": "01.03.2027", "time": {"start": "", "end": "16:00"}}
            ]
        }

        assert parse_from_json(data) == []


class TestGenerateSchedule:
    def test_returns_three_slots_inside_working_hours(self, service, table_client):
        table_client.get_milestones.return_value = {}
        schema = schedule_schema()

        result = generate(service, schema)

        assert len(result.schedule) == 3
        assert result.schedule == sorted(result.schedule)
        for slot in result.schedule:
            assert schema.start_date <= slot <= schema.end_date
            assert 15 <= slot.hour < 19
            assert slot.minute in (0, 30)
            assert slot.weekday() < 5
        table_client.get_milestones.assert_awaited_once_with("Петров П.П.", 2027)

    def test_skips_occupied_interval(self, service, table_client):
        table_client.get_milestones.return_value = {
            "milestone_1": [
                {"day": "01.03.2027", "time": {"start": "15:00", "end": "16:00"}}
            ]
        }
        schema = schedule_schema(
            start_date="2027-03-01T15:00:00",
            end_date="2027-03-01T17:00:00",
        )

        candidates = asyncio.run(service._generate_candidate_starts(schema))

        assert candidates == [
            datetime(2027, 3, 1, 16, 0),
            datetime(2027, 3, 1, 16, 30),
        ]

    def test_returns_404_when_there_are_no_work_days(self, service, table_client):
        table_client.get_milestones.return_value = {}
        schema = schedule_schema(
            start_date="2027-03-06T15:00:00",
            end_date="2027-03-07T19:00:00",
        )

        with pytest.raises(HTTPException) as error:
            generate(service, schema)

        assert error.value.status_code == 404


class TestScheduleEndpoint:
    def test_returns_generated_schedule(self, client, table_client):
        table_client.get_milestones.return_value = {}

        response = client.post("/milestone-schedule", json=schedule_payload())

        assert response.status_code == 200
        assert len(response.json()["schedule"]) == 3

    def test_rejects_end_date_before_start_date(self, client):
        response = client.post(
            "/milestone-schedule",
            json=schedule_payload(end_date="2027-03-01T15:00:00"),
        )

        assert response.status_code == 422


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.text == "ok"
