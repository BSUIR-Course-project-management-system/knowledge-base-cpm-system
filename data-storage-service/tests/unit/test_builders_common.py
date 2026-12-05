from datetime import date, datetime, time

from app.builders.common import (
    clean_str,
    find_first,
    normalize,
    parse_clock,
    parse_day,
    to_int,
)


class TestNormalize:
    def test_lower_strip_and_yo(self) -> None:
        assert normalize("  ЁЖИК  ") == "ежик"

    def test_non_string(self) -> None:
        assert normalize(42) == "42"


class TestFindFirst:
    def test_finds_in_flat_dict(self) -> None:
        assert find_first({"key": "value"}, "key") == "value"

    def test_finds_in_nested_dict(self) -> None:
        assert find_first({"outer": {"inner": {"target": 42}}}, "target") == 42

    def test_finds_in_list(self) -> None:
        data = [{"a": 1}, {"target": 99}]

        assert find_first(data, "target") == 99

    def test_none_value_is_not_replaced_by_default(self) -> None:
        assert find_first({"key": None}, "key", default="missing") is None

    def test_missing_returns_default(self) -> None:
        assert find_first({"a": 1}, "missing") is None
        assert find_first({"a": 1}, "missing", default="x") == "x"

    def test_primitive_returns_default(self) -> None:
        assert find_first("text", "key", default="x") == "x"


class TestCleanStr:
    def test_none_and_empty(self) -> None:
        assert clean_str(None) is None
        assert clean_str("") is None
        assert clean_str("   ") is None

    def test_strips_text(self) -> None:
        assert clean_str("  Строка  ") == "Строка"

    def test_nested_values_are_missing(self) -> None:
        assert clean_str({"a": 1}) is None
        assert clean_str([1, 2]) is None

    def test_numbers_are_stringified(self) -> None:
        assert clean_str(42) == "42"
        assert clean_str(1.5) == "1.5"


class TestToInt:
    def test_integers(self) -> None:
        assert to_int(9) == 9
        assert to_int(-2) == -2

    def test_integral_floats(self) -> None:
        assert to_int(9.0) == 9

    def test_fractional_floats_are_rejected(self) -> None:
        assert to_int(9.5) is None

    def test_string_integers(self) -> None:
        assert to_int("9") == 9
        assert to_int("+9") == 9
        assert to_int(" 9 ") == 9

    def test_string_integral_decimals(self) -> None:
        assert to_int("9.0") == 9
        assert to_int("9,0") == 9

    def test_string_fractional_decimals_are_rejected(self) -> None:
        assert to_int("9.5") is None
        assert to_int("9,5") is None

    def test_invalid_values(self) -> None:
        assert to_int(None) is None
        assert to_int(True) is None
        assert to_int("abc") is None
        assert to_int("") is None


class TestParseDay:
    def test_day_and_month_use_default_year(self) -> None:
        assert parse_day("09.04", 2026) == date(2026, 4, 9)

    def test_year_in_value_is_used(self) -> None:
        assert parse_day("09.04.2025", 2026) == date(2025, 4, 9)
        assert parse_day("09.04.25", 2026) == date(2025, 4, 9)
        assert parse_day("09.04.1999", 2026) == date(1999, 4, 9)

    def test_two_digit_year_uses_strptime_rule(self) -> None:
        assert parse_day("09.04.68", 2026) == date(2068, 4, 9)
        assert parse_day("09.04.69", 2026) == date(1969, 4, 9)

    def test_numeric_separators(self) -> None:
        assert parse_day("27-11", 2026) == date(2026, 11, 27)
        assert parse_day("27/11", 2026) == date(2026, 11, 27)

    def test_russian_month_names(self) -> None:
        assert parse_day("28 сентября", 2026) == date(2026, 9, 28)
        assert parse_day("8 октября", 2026) == date(2026, 10, 8)
        assert parse_day("8 ОКТЯБРЯ", 2026) == date(2026, 10, 8)

    def test_short_russian_month_names(self) -> None:
        assert parse_day("8окт", 2026) == date(2026, 10, 8)
        assert parse_day("8 окт.", 2026) == date(2026, 10, 8)
        assert parse_day("28 сент.", 2026) == date(2026, 9, 28)

    def test_year_after_month_is_used(self) -> None:
        assert parse_day("8 октября 2025", 2026) == date(2025, 10, 8)
        assert parse_day("8окт2025", 2026) == date(2025, 10, 8)

    def test_range_uses_first_date(self) -> None:
        assert parse_day("28 сентября — 2 октября", 2026) == date(2026, 9, 28)
        assert parse_day("28.09-02.10", 2026) == date(2026, 9, 28)
        assert parse_day("28.09 - 02.10", 2026) == date(2026, 9, 28)
        assert parse_day("28 сентября по 2 октября", 2026) == date(2026, 9, 28)
        assert parse_day("8окт-9окт", 2026) == date(2026, 10, 8)
        assert parse_day("с 28 сентября по 2 октября", 2026) == date(
            2026, 9, 28
        )
        assert parse_day("28.09.2025-02.10.2025", 2026) == date(2025, 9, 28)
        assert parse_day(
            "28 сентября 2025 — 2 октября 2025", 2026
        ) == date(2025, 9, 28)

    def test_date_and_datetime_objects(self) -> None:
        assert parse_day(date(2026, 4, 9), 2030) == date(2026, 4, 9)
        assert parse_day(datetime(2026, 4, 9, 10, 0), 2030) == date(2026, 4, 9)

    def test_invalid_dates(self) -> None:
        assert parse_day("31.02.2026", 2026) is None
        assert parse_day("29.02.2025", 2026) is None
        assert parse_day("32 октября", 2026) is None
        assert parse_day("8 мартобря", 2026) is None
        assert parse_day("", 2026) is None
        assert parse_day(None, 2026) is None
        assert parse_day("2026-04-09", 2026) is None


class TestParseClock:
    def test_hours_and_minutes(self) -> None:
        assert parse_clock("10:00") == time(10, 0)
        assert parse_clock("9:05") == time(9, 5)

    def test_time_and_datetime_objects(self) -> None:
        assert parse_clock(time(10, 0)) == time(10, 0)
        assert parse_clock(datetime(2026, 4, 9, 10, 0, 30)) == time(10, 0)

    def test_invalid_values(self) -> None:
        assert parse_clock("24:00") is None
        assert parse_clock("10:60") is None
        assert parse_clock("10") is None
        assert parse_clock("") is None
        assert parse_clock(None) is None
