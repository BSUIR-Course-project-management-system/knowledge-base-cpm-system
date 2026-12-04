def fill_merges(rows: list[list], merges: list[dict]) -> list[list]:
    """Разворачивает объединённые ячейки Google Sheets в обычную таблицу.

    Значение левой верхней ячейки каждого merge-диапазона копируется во все
    ячейки диапазона. Строки и столбцы при необходимости дополняются пустыми
    значениями до конца диапазона.

    Функция не изменяет входной ``rows``: возвращается новая таблица.
    Merge-диапазоны, начинающиеся за пределами существующих значений,
    пропускаются, чтобы не создавать данные из пустоты.

    :param rows: Строки листа.
    :type rows: list[list]
    :param merges: Описания объединённых диапазонов из Google Sheets API.
    :type merges: list[dict]
    :return: Новая таблица с развёрнутыми объединёнными ячейками.
    :rtype: list[list]
    """
    result = [list(row) for row in rows]

    for merge in merges:
        start_row = merge.get("startRowIndex", 0)
        end_row = merge.get("endRowIndex", 0)
        start_col = merge.get("startColumnIndex", 0)
        end_col = merge.get("endColumnIndex", 0)

        if start_row < 0 or start_col < 0:
            continue
        if end_row <= start_row or end_col <= start_col:
            continue
        if start_row >= len(result):
            continue
        if start_col >= len(result[start_row]):
            continue

        value = result[start_row][start_col]
        # !: fill_merges добавляет строки до endRowIndex в отличие
        # от ранее используемого gspread. Проверить вертикальные merges
        # равенство с старыми json мб лишние записи.
        while len(result) < end_row:
            result.append([])
        for row_index in range(start_row, end_row):
            row = result[row_index]
            if len(row) < end_col:
                row.extend([""] * (end_col - len(row)))
            for col_index in range(start_col, end_col):
                row[col_index] = value

    return result
