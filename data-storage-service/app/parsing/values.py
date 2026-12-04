import re

import pandas as pd


class ValueConverter:
    """Преобразует значения ячеек к типам, пригодным для JSON.

    Boolean-маппинг читается один раз при создании объекта.

    :param boolean_mapping: Маппинг ``{"true": {...}, "false": {...}}``.
    :type boolean_mapping: dict[str, dict[str, bool]]
    """

    def __init__(self, boolean_mapping: dict[str, dict[str, bool]]) -> None:
        self._true_aliases = {
            str(alias).strip().lower()
            for alias in boolean_mapping.get("true", {})
        }
        self._false_aliases = {
            str(alias).strip().lower()
            for alias in boolean_mapping.get("false", {})
        }

    def convert(self, value: object) -> object:
        """Преобразует значение ячейки.

        :param value: Исходное значение.
        :type value: object
        :return: ``None`` для пустых значений, ``bool``, ``int``, ``float``
            или строку без пробелов по краям.
        :rtype: object
        """
        if value is None:
            return None

        try:
            if bool(pd.isna(value)):
                return None
        except (TypeError, ValueError):
            pass

        if isinstance(value, str):
            text = value.strip()
            if not text:
                return None

            alias = text.lower()
            if alias in self._true_aliases:
                return True
            if alias in self._false_aliases:
                return False

            if re.fullmatch(r"[-+]?\d+", text):
                return int(text)

            normalized = text.replace(",", ".")
            if re.fullmatch(r"[-+]?\d*\.?\d+", normalized):
                return float(normalized)

            return text

        return value
