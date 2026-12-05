import pandas as pd

from app.parsing.values import ValueConverter


class TestValueConverter:
    def test_none_becomes_none(self, value_converter: ValueConverter) -> None:
        assert value_converter.convert(None) is None

    def test_empty_and_whitespace_become_none(
        self, value_converter: ValueConverter
    ) -> None:
        assert value_converter.convert("") is None
        assert value_converter.convert("   ") is None

    def test_pandas_missing_values_become_none(
        self, value_converter: ValueConverter
    ) -> None:
        assert value_converter.convert(pd.NA) is None
        assert value_converter.convert(float("nan")) is None
        assert value_converter.convert(pd.NaT) is None

    def test_integer_strings(self, value_converter: ValueConverter) -> None:
        assert value_converter.convert("42") == 42
        assert value_converter.convert("-10") == -10
        assert value_converter.convert("+7") == 7

    def test_float_strings_with_dot_and_comma(
        self, value_converter: ValueConverter
    ) -> None:
        assert value_converter.convert("3.14") == 3.14
        assert value_converter.convert("3,14") == 3.14
        assert value_converter.convert(".5") == 0.5

    def test_boolean_aliases_are_case_insensitive(
        self, value_converter: ValueConverter
    ) -> None:
        assert value_converter.convert("да") is True
        assert value_converter.convert("ДА") is True
        assert value_converter.convert("нет") is False
        assert value_converter.convert("НЕТ") is False

    def test_plain_text_is_stripped(
        self, value_converter: ValueConverter
    ) -> None:
        assert value_converter.convert("  Разработка ИИ  ") == "Разработка ИИ"

    def test_non_numeric_text_is_preserved(
        self, value_converter: ValueConverter
    ) -> None:
        assert value_converter.convert("a,b") == "a,b"
        assert value_converter.convert("1e3") == "1e3"
        assert value_converter.convert("nan") == "nan"

    def test_non_string_scalars_are_preserved(
        self, value_converter: ValueConverter
    ) -> None:
        assert value_converter.convert(100) == 100
        assert value_converter.convert(1.5) == 1.5
        assert value_converter.convert(True) is True

    def test_non_scalar_is_preserved(self, value_converter: ValueConverter) -> None:
        value = [1, 2, 3]

        assert value_converter.convert(value) is value

    def test_boolean_mapping_is_copied_at_init(self) -> None:
        mapping: dict[str, dict[str, bool]] = {
            "true": {"да": True},
            "false": {"нет": False},
        }
        converter = ValueConverter(mapping)
        mapping["true"]["ага"] = True

        assert converter.convert("ага") == "ага"
