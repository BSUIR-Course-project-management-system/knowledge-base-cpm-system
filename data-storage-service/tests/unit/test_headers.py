from app.parsing.headers import (
    HIERARCHY_DIVIDE_SYMBOL,
    HeaderBuilder,
    normalize,
)


class TestNormalize:
    def test_lowercase_strip_and_yo(self) -> None:
        assert normalize("  ЁЖИК  ") == "ежик"

    def test_non_string_is_converted(self) -> None:
        assert normalize(42) == "42"


class TestPad:
    def test_pads_rows_to_max_length(self) -> None:
        builder = HeaderBuilder()

        result = builder.pad([["a"], ["b", "c", "d"]])

        assert result == [["a", "", ""], ["b", "c", "d"]]

    def test_keeps_original_value_types(self) -> None:
        builder = HeaderBuilder()

        result = builder.pad([["a", 5, 1.5]])

        assert result == [["a", 5, 1.5]]

    def test_empty_table(self) -> None:
        assert HeaderBuilder().pad([]) == []


class TestHeaderHeight:
    def test_single_header_row(self) -> None:
        table = [["Тема", "Куратор"], ["Тема 1", "Куратор 1"]]

        assert HeaderBuilder().header_height(table) == 1

    def test_two_header_rows(self) -> None:
        table = [
            ["Оценки", "Оценки", "ФИО"],
            ["Оценки", "Итог", "ФИО"],
            ["5", "5", "Иванов"],
        ]

        assert HeaderBuilder().header_height(table) == 2

    def test_first_column_constant_until_end_does_not_crash(self) -> None:
        table = [["X", "a"], ["X", "b"], ["X", "c"]]

        assert HeaderBuilder().header_height(table) == 3

    def test_empty_table_returns_zero(self) -> None:
        assert HeaderBuilder().header_height([]) == 0

    def test_short_first_row_does_not_crash(self) -> None:
        assert HeaderBuilder().header_height([[], ["a"]]) == 1


class TestBuild:
    def test_builds_hierarchical_keys(self) -> None:
        header_rows = [
            ["Оценки", "Оценки", "ФИО"],
            ["Итог", "Округлённая", "ФИО"],
        ]

        keys = HeaderBuilder().build(header_rows)

        assert keys == [
            f"Оценки{HIERARCHY_DIVIDE_SYMBOL}Итог",
            f"Оценки{HIERARCHY_DIVIDE_SYMBOL}Округлённая",
            "ФИО",
        ]

    def test_collapses_consecutive_equal_parts(self) -> None:
        header_rows = [["ФИО", "ФИО"], ["ФИО", "Куратор"]]

        keys = HeaderBuilder().build(header_rows)

        assert keys == ["ФИО", f"ФИО{HIERARCHY_DIVIDE_SYMBOL}Куратор"]

    def test_empty_header_gets_column_name(self) -> None:
        assert HeaderBuilder().build([["", "Тема"]]) == ["col_0", "Тема"]

    def test_non_string_header_is_converted(self) -> None:
        assert HeaderBuilder().build([[1, 2]]) == ["1", "2"]

    def test_skips_empty_parts(self) -> None:
        header_rows = [["", "Оценки"], ["ФИО", "Итог"]]

        keys = HeaderBuilder().build(header_rows)

        assert keys == ["ФИО", f"Оценки{HIERARCHY_DIVIDE_SYMBOL}Итог"]

    def test_empty_header_rows(self) -> None:
        assert HeaderBuilder().build([]) == []
