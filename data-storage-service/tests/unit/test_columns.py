from app.parsing.columns import ColumnMapper
from app.parsing.headers import HIERARCHY_DIVIDE_SYMBOL


class TestColumnMapper:
    def test_maps_flat_exact_header(self, column_mapper: ColumnMapper) -> None:
        assert column_mapper.map("Тема") == "topic"

    def test_normalizes_case_and_yo(self, column_mapper: ColumnMapper) -> None:
        assert (
            column_mapper.map("ОКРУГЛЁННАЯ ИТОГОВАЯ ОЦЕНКА")
            == "rounded_final_grade"
        )

    def test_maps_each_part_of_composite_header(
        self, column_mapper: ColumnMapper
    ) -> None:
        assert (
            column_mapper.map(f"Оценки{HIERARCHY_DIVIDE_SYMBOL}Итоговая оценка")
            == f"grades{HIERARCHY_DIVIDE_SYMBOL}final_grade"
        )

    def test_preserves_numeric_suffix_in_composite_part(
        self, column_mapper: ColumnMapper
    ) -> None:
        assert (
            column_mapper.map(f"Опроцентовка 2{HIERARCHY_DIVIDE_SYMBOL}Тема")
            == f"milestone_ 2{HIERARCHY_DIVIDE_SYMBOL}topic"
        )

    def test_drops_letter_suffix_in_composite_part(
        self, column_mapper: ColumnMapper
    ) -> None:
        assert (
            column_mapper.map(f"Кураторы{HIERARCHY_DIVIDE_SYMBOL}ФИО")
            == f"curator{HIERARCHY_DIVIDE_SYMBOL}student"
        )

    def test_keeps_unmapped_composite_part_normalized(
        self, column_mapper: ColumnMapper
    ) -> None:
        assert (
            column_mapper.map(f"Тема{HIERARCHY_DIVIDE_SYMBOL}Неизвестно")
            == f"topic{HIERARCHY_DIVIDE_SYMBOL}неизвестно"
        )

    def test_unmapped_flat_header_becomes_extra(
        self, column_mapper: ColumnMapper
    ) -> None:
        assert (
            column_mapper.map("Неизвестный заголовок")
            == f"extra{HIERARCHY_DIVIDE_SYMBOL}Неизвестный заголовок"
        )

    def test_longest_prefix_wins(self) -> None:
        mapper = ColumnMapper(
            {
                "short": ["тема"],
                "long": ["тема проекта"],
            }
        )

        assert (
            mapper.map(f"Тема проекта 2{HIERARCHY_DIVIDE_SYMBOL}Тема")
            == f"long 2{HIERARCHY_DIVIDE_SYMBOL}short"
        )

    def test_exact_alias_wins_over_prefix(self) -> None:
        mapper = ColumnMapper(
            {
                "exact": ["тема"],
                "long": ["тема проекта"],
            }
        )

        assert (
            mapper.map(f"Тема{HIERARCHY_DIVIDE_SYMBOL}Тема проекта")
            == f"exact{HIERARCHY_DIVIDE_SYMBOL}long"
        )
