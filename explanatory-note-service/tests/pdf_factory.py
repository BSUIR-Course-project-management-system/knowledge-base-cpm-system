"""Сборка PDF-файлов для тестов (шрифт с кириллицей ищется в системе)."""

from __future__ import annotations

from pathlib import Path

import fitz
import pytest

FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
)
BOLD_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
)


def font_paths() -> tuple[str, str]:
    regular = next((path for path in FONT_CANDIDATES if Path(path).is_file()), None)
    bold = next((path for path in BOLD_CANDIDATES if Path(path).is_file()), None)
    if regular is None:
        pytest.skip("в системе нет шрифта с кириллицей для генерации PDF")
    if bold is None:
        # Подставить обычный шрифт вместо жирного нельзя: тогда заголовки
        # не распознаются как жирные и тесты падают по неверной причине.
        pytest.skip("в системе нет жирного шрифта с кириллицей для генерации PDF")
    return regular, bold


class PdfBuilder:
    def __init__(self, page_size=(595, 842)):
        self.regular, self.bold = font_paths()
        self.document = fitz.open()
        self.page = self.document.new_page(width=page_size[0], height=page_size[1])
        self.page.insert_font(fontname="dv", fontfile=self.regular)
        self.page.insert_font(fontname="DejaVuSans-Bold", fontfile=self.bold)
        self.y = 60.0

    def new_page(self) -> None:
        self.page = self.document.new_page()
        self.page.insert_font(fontname="dv", fontfile=self.regular)
        self.page.insert_font(fontname="DejaVuSans-Bold", fontfile=self.bold)
        self.y = 60.0

    def add(self, text: str, bold: bool = False, size: int = 12, x: float = 60) -> None:
        self.page.insert_text(
            (x, self.y),
            text,
            fontname="DejaVuSans-Bold" if bold else "dv",
            fontsize=size,
        )
        self.y += 18
        if bold:
            self.y += 8

    def add_raw(self, x: float, y: float, text: str, bold: bool = False, size: int = 12):
        self.page.insert_text(
            (x, y), text, fontname="DejaVuSans-Bold" if bold else "dv", fontsize=size
        )

    def table(self, x0: float, y0: float, x1: float, y1: float) -> None:
        self.page.draw_rect(fitz.Rect(x0, y0, x1, y1), color=(0, 0, 0), width=1)
        self.page.draw_line((x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2), color=(0, 0, 0))
        self.page.draw_line(((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1), color=(0, 0, 0))

    def image(self, x0: float, y0: float, x1: float, y1: float) -> None:
        pixmap = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 80, 40), 0)
        pixmap.clear_with(200)
        self.page.insert_image(fitz.Rect(x0, y0, x1, y1), stream=pixmap.tobytes("png"))

    def save(self, path: Path) -> Path:
        self.document.save(path)
        return path


def build_clean_note(
    path: Path,
    *,
    table_caption_below: bool = False,
    page_size=(595, 842),
) -> Path:
    builder = PdfBuilder(page_size)
    builder.add("СОДЕРЖАНИЕ", bold=True)
    builder.add("Содержание.")
    builder.add("ВВЕДЕНИЕ", bold=True)
    builder.add("Актуальность темы [1].")
    builder.add("1 АНАЛИЗ", bold=True)
    builder.add("В работе рассмотрены решения [2]. См. таблицу 1.1.")

    if not table_caption_below:
        builder.add("Таблица 1.1 – Сравнение подходов")
    builder.table(60, builder.y, 360, builder.y + 50)
    builder.add_raw(70, builder.y + 18, "Подход")
    builder.add_raw(220, builder.y + 18, "Оценка")
    builder.add_raw(70, builder.y + 43, "A")
    builder.add_raw(220, builder.y + 43, "5")
    builder.y += 70
    if table_caption_below:
        builder.add("Таблица 1.1 – Сравнение подходов")

    builder.add("1.1 Вывод", bold=True)
    builder.add("Вывод по разделу.")
    builder.add("Перечисление:")
    builder.add("– Первый элемент;")
    builder.add("– Второй элемент.")
    builder.add("ЗАКЛЮЧЕНИЕ", bold=True)
    builder.add("Итоги.")
    builder.add("СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ", bold=True)
    for index in range(1, 11):
        builder.add(
            f"[{index}] Автор {index}. Книга. – М. : Наука, {2000 + index}. – 100 с."
        )
    return builder.save(path)
