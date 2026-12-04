from collections.abc import Sequence

HIERARCHY_DIVIDE_SYMBOL = "␟"


def normalize(text: object) -> str:
    """Нормализует текст для сравнения заголовков.

    :param text: Исходное значение.
    :return: Строка без пробелов по краям, в нижнем регистре, без ``ё``.
    :rtype: str
    """
    return str(text).strip().lower().replace("ё", "е")


def _cell(row: Sequence[object], index: int) -> object:
    """Возвращает значение ячейки или пустую строку, если столбца нет."""
    if index < 0 or index >= len(row):
        return ""
    return row[index]


class HeaderBuilder:
    """Строит иерархические заголовки таблицы.

    :param divide_symbol: Разделитель уровней заголовка.
    :type divide_symbol: str
    """

    def __init__(self, divide_symbol: str = HIERARCHY_DIVIDE_SYMBOL) -> None:
        self._divide_symbol = divide_symbol

    def pad(self, rows: Sequence[Sequence[object]]) -> list[list]:
        """Дополняет строки пустыми значениями до одинаковой длины.

        Значения ячеек не преобразуются, меняется только длина строк.

        :param rows: Исходные строки.
        :type rows: Sequence[Sequence[object]]
        :return: Новый список строк одинаковой длины.
        :rtype: list[list]
        """
        max_cols = max((len(row) for row in rows), default=0)
        return [list(row) + [""] * (max_cols - len(row)) for row in rows]

    def header_height(
        self,
        table: Sequence[Sequence[object]],
        start_row: int = 0,
        start_col: int = 0,
    ) -> int:
        """Определяет число строк заголовка.

        Высота считается по повторяющемуся значению в первом столбце:
        как только значение меняется, заголовок заканчивается. Если первый
        столбец одинаков до конца таблицы, заголовком считается вся таблица.

        :param table: Таблица с заголовками.
        :type table: Sequence[Sequence[object]]
        :param start_row: Индекс первой строки заголовка.
        :type start_row: int
        :param start_col: Индекс столбца, по которому определяется высота.
        :type start_col: int
        :return: Количество строк заголовка, ``0`` для пустой таблицы.
        :rtype: int
        """
        if not table or start_row >= len(table) or start_row < 0:
            return 0

        first_header = _cell(table[start_row], start_col)
        row = start_row + 1
        while row < len(table) and normalize(_cell(table[row], start_col)) == normalize(
            first_header
        ):
            row += 1
        return row - start_row

    def build(self, header_rows: Sequence[Sequence[object]]) -> list[str]:
        """Строит ключи столбцов из строк заголовка.

        Подряд идущие одинаковые части одного столбца схлопываются,
        пустые части пропускаются. Столбец без заголовка получает ``col_<i>``.

        :param header_rows: Строки заголовка.
        :type header_rows: Sequence[Sequence[object]]
        :return: Ключи столбцов.
        :rtype: list[str]
        """
        max_cols = max((len(row) for row in header_rows), default=0)
        keys: list[str] = []

        for col in range(max_cols):
            parts: list[str] = []
            for row in header_rows:
                value = str(_cell(row, col)).strip()
                if value and (not parts or parts[-1] != value):
                    parts.append(value)
            keys.append(self._divide_symbol.join(parts) if parts else f"col_{col}")

        return keys
