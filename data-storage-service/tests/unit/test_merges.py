from app.adapters.google.merges import fill_merges


def _merge(
    start_row: int,
    end_row: int,
    start_col: int,
    end_col: int,
) -> dict:
    return {
        "startRowIndex": start_row,
        "endRowIndex": end_row,
        "startColumnIndex": start_col,
        "endColumnIndex": end_col,
    }


class TestFillMerges:
    def test_fills_rectangular_range(self) -> None:
        rows = [["A", ""], ["", ""]]
        merges = [_merge(0, 2, 0, 2)]

        result = fill_merges(rows, merges)

        assert result == [["A", "A"], ["A", "A"]]

    def test_does_not_modify_input_rows(self) -> None:
        rows = [["A", ""], ["", ""]]
        merges = [_merge(0, 2, 0, 2)]

        fill_merges(rows, merges)

        assert rows == [["A", ""], ["", ""]]

    def test_pads_short_rows_to_merge_end(self) -> None:
        rows = [["A"], ["B"]]
        merges = [_merge(0, 1, 0, 3)]

        result = fill_merges(rows, merges)

        assert result == [["A", "A", "A"], ["B"]]

    def test_pads_rows_to_merge_end(self) -> None:
        rows = [["A", ""]]
        merges = [_merge(0, 2, 0, 2)]

        result = fill_merges(rows, merges)

        assert result == [["A", "A"], ["A", "A"]]

    def test_skips_merge_starting_below_values(self) -> None:
        rows = [["A"]]
        merges = [_merge(2, 3, 0, 1)]

        result = fill_merges(rows, merges)

        assert result == [["A"]]

    def test_skips_merge_starting_right_of_row(self) -> None:
        rows = [["A"]]
        merges = [_merge(0, 1, 1, 2)]

        result = fill_merges(rows, merges)

        assert result == [["A"]]

    def test_skips_empty_or_inverted_range(self) -> None:
        rows = [["A", "B"]]

        result = fill_merges(
            rows,
            [
                _merge(0, 0, 0, 1),
                _merge(0, 1, 1, 1),
                _merge(-1, 1, 0, 1),
            ],
        )

        assert result == [["A", "B"]]

    def test_applies_multiple_merges(self) -> None:
        rows = [["A", "", "B", ""]]
        merges = [
            _merge(0, 1, 0, 2),
            _merge(0, 1, 2, 4),
        ]

        result = fill_merges(rows, merges)

        assert result == [["A", "A", "B", "B"]]

    def test_empty_rows_stay_empty(self) -> None:
        assert fill_merges([], [_merge(0, 2, 0, 2)]) == []

    def test_no_merges_returns_copy(self) -> None:
        rows = [["A", "B"]]

        result = fill_merges(rows, [])

        assert result == rows
        assert result is not rows
        assert result[0] is not rows[0]
