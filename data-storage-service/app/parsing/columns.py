import re

from app.parsing.headers import HIERARCHY_DIVIDE_SYMBOL, normalize


class ColumnMapper:
    """Сопоставляет заголовки таблицы каноническим ключам.

    Обратный маппинг строится один раз. Каждая часть составного заголовка
    сопоставляется отдельно: сначала точное совпадение, затем самый длинный
    подходящий префикс с сохранением суффикса из цифр, пробелов и знаков.

    :param mapping: Прямой маппинг ``{канонический_ключ: [алиасы]}``.
    :type mapping: dict[str, list[str]]
    :param divide_symbol: Разделитель уровней заголовка.
    :type divide_symbol: str
    """

    def __init__(
        self,
        mapping: dict[str, list[str]],
        divide_symbol: str = HIERARCHY_DIVIDE_SYMBOL,
    ) -> None:
        self._divide_symbol = divide_symbol
        self._reverse: dict[str, str] = {
            normalize(alias): target
            for target, aliases in mapping.items()
            for alias in aliases
        }
        self._keys_by_length = sorted(self._reverse, key=len, reverse=True)

    def map(self, header: str) -> str:
        """Преобразует заголовок столбца в канонический ключ.

        :param header: Исходный заголовок.
        :type header: str
        :return: Канонический ключ или ``extra␟<исходный заголовок>``.
        :rtype: str
        """
        normalized = normalize(header)
        target = self._reverse.get(normalized)

        if self._divide_symbol in header:
            parts = normalized.split(self._divide_symbol)
            target = self._divide_symbol.join(
                self._map_part(part) for part in parts
            )

        if target:
            return target
        return f"extra{self._divide_symbol}{header}"

    def _map_part(self, normalized_part: str) -> str:
        """Сопоставляет одну часть заголовка с сохранением суффикса.

        :param normalized_part: Нормализованная часть заголовка.
        :type normalized_part: str
        :return: Канонический ключ с суффиксом или исходная часть.
        :rtype: str
        """
        exact = self._reverse.get(normalized_part)
        if exact is not None:
            return exact

        for key in self._keys_by_length:
            if not normalized_part.startswith(key):
                continue
            suffix = normalized_part[len(key) :]
            if not suffix or re.fullmatch(r"[\d\s\W]*", suffix):
                return self._reverse[key] + suffix
            return self._reverse[key]

        return normalized_part
