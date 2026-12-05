from __future__ import annotations

import pytest

from app.config import DEFAULT_RULES_PATH
from app.core.exceptions import DocumentExtractionError
from app.note_checker.extraction.pdf_paragraphs import extract_pdf
from app.note_checker.rules.engine import RuleIndex, load_rule_set
from pdf_factory import PdfBuilder, build_clean_note

RULES = RuleIndex(load_rule_set(DEFAULT_RULES_PATH))


def _ids(findings) -> list[str]:
    return [finding.rule_id for finding in findings]


def test_extracts_and_checks_clean_note(tmp_path):
    path = build_clean_note(tmp_path / "clean.pdf")
    document = extract_pdf(path, "clean.pdf")

    assert [heading.title for heading in document.headings] == [
        "СОДЕРЖАНИЕ",
        "ВВЕДЕНИЕ",
        "АНАЛИЗ",
        "Вывод",
        "ЗАКЛЮЧЕНИЕ",
        "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ",
    ]
    assert document.tables[0].number == "1.1"
    assert document.tables[0].caption_position == "above"
    assert document.tables[0].cells == [["Подход", "Оценка"], ["A", "5"]]
    assert [item.text for item in document.lists[0].items] == [
        "– Первый элемент;",
        "– Второй элемент.",
    ]
    assert len(document.bibliography) == 10

    assert RULES.apply(document) == []


def test_table_caption_below_is_extracted(tmp_path):
    path = build_clean_note(tmp_path / "below.pdf", table_caption_below=True)
    document = extract_pdf(path, "below.pdf")
    assert document.tables[0].caption_position == "below"


def test_figure_caption_below_image(tmp_path):
    builder = PdfBuilder()
    builder.add("1 АНАЛИЗ", bold=True)
    builder.add("См. рисунок 1.1.")
    builder.image(60, builder.y, 260, builder.y + 80)
    builder.y += 100
    builder.add("Рисунок 1.1 – Схема системы")
    path = builder.save(tmp_path / "figure.pdf")

    document = extract_pdf(path, "figure.pdf")
    assert len(document.figures) == 1
    assert document.figures[0].number == "1.1"
    assert document.figures[0].caption_position == "below"


def test_pdf_without_cyrillic_is_rejected(tmp_path):
    builder = PdfBuilder()
    builder.add("Lorem ipsum dolor sit amet, consectetur adipiscing elit.")
    path = builder.save(tmp_path / "latin.pdf")
    with pytest.raises(DocumentExtractionError, match="корректно извлечь текст"):
        extract_pdf(path, "latin.pdf")


def test_pdf_with_mojibake_text_is_repaired(tmp_path):
    original = "Обзор существующих решений и подходов к проектированию системы"
    mojibake = original.encode("cp1251").decode("latin-1")
    builder = PdfBuilder()
    builder.add(mojibake)
    path = builder.save(tmp_path / "mojibake.pdf")

    document = extract_pdf(path, "mojibake.pdf")
    assert "Обзор существующих решений" in document.full_text()


def test_empty_pdf_is_rejected(tmp_path):
    builder = PdfBuilder()
    path = builder.save(tmp_path / "empty.pdf")
    with pytest.raises(DocumentExtractionError, match="текстовый слой"):
        extract_pdf(path, "empty.pdf")


def test_front_matter_pages_are_classified(tmp_path):
    builder = PdfBuilder()
    for text in (
        "ПОЯСНИТЕЛЬНАЯ ЗАПИСКА",
        "на тему: Решатель задач",
        "Студент гр. ИУ-21 Иванов И. И.",
        "Проверяющий Петров П. П.",
        "Заведующий кафедрой ИИТ Сидоров С. С.",
        "Минск 2026",
    ):
        builder.add(text)
    builder.new_page()
    for text in (
        "ЗАДАНИЕ по курсовому проекту",
        "Специальность 1-11-1111-01",
        "1. Тема работы: Решатель задач",
        "2. Срок сдачи: 05.12.2026",
        "4. Содержание пояснительной записки: Введение 1 Анализ Заключение",
        "Дата выдачи задания: 12.09.2026",
        "Куратор: Петров П. П.",
        "Задание принял: Иванов И. И.",
    ):
        builder.add(text)
    builder.new_page()
    builder.add("КАЛЕНДАРНЫЙ ПЛАН")
    builder.add("1 Подбор литературы 10 12.09-20.09")
    builder.new_page()
    for text in (
        "СОДЕРЖАНИЕ",
        "Введение ..... 5",
        "1 Анализ ..... 7",
        "1.1 Характеристика ..... 7",
        "Заключение ..... 20",
    ):
        builder.add(text)
    builder.new_page()
    for text in (
        "ПЕРЕЧЕНЬ УСЛОВНЫХ ОБОЗНАЧЕНИЙ",
        "БД — база данных;",
        "API — интерфейс.",
    ):
        builder.add(text)
    path = builder.save(tmp_path / "front.pdf")

    document = extract_pdf(path, "front.pdf")

    assert [(page.number, page.role.value) for page in document.pages] == [
        (1, "title"),
        (2, "assignment"),
        (3, "assignment"),
        (4, "toc"),
        (5, "abbreviations"),
    ]
    assert "STR-ASSIGN-001" not in _ids(RULES.apply(document))
    assert "STR-TOC-001" not in _ids(RULES.apply(document))

    builder = PdfBuilder()
    builder.y = 100
    for page_number in (1, 2):
        builder.add_raw(60, 20, "БГУИР КУРСОВОЙ ПРОЕКТ")
        builder.add_raw(290, 800, str(page_number))
        builder.add("СОДЕРЖАНИЕ", bold=True)
        builder.add("Содержание.")
        if page_number == 1:
            builder.new_page()
            builder.y = 100

    path = builder.save(tmp_path / "headers.pdf")
    document = extract_pdf(path, "headers.pdf")
    text = document.full_text()
    assert "КУРСОВОЙ ПРОЕКТ" not in text
    assert "СОДЕРЖАНИЕ" in text


def test_assignment_and_title_columns_are_paired_with_values(tmp_path):
    """Подписи и значения в таблице идут отдельными колонками.

    PyMuPDF отдаёт их двумя блоками (сначала все подписи, потом значения).
    Проверка не должна объявлять заполненные поля пустыми.
    """
    builder = PdfBuilder()
    builder.y = 60
    builder.add("МИНИСТЕРСТВО ОБРАЗОВАНИЯ РЕСПУБЛИКИ БЕЛАРУСЬ")
    builder.add("БЕЛОРУССКИЙ ГОСУДАРСТВЕННЫЙ УНИВЕРСИТЕТ")
    builder.add("ПОЯСНИТЕЛЬНАЯ ЗАПИСКА", bold=True)
    builder.add("на тему: Решатель задач")
    title_fields = (
        ("Студент гр.", "ИУ-21 Иванов И. И."),
        ("Проверяющий", "Петров П. П."),
        ("Заведующий кафедрой", "Сидоров С. С."),
    )
    for index, (label, value) in enumerate(title_fields):
        builder.add_raw(60, 300 + index * 30, label)
        builder.add_raw(320, 300 + index * 30, value)
    builder.add_raw(60, 500, "Минск 2026")

    builder.new_page()
    builder.add_raw(200, 60, "ЗАДАНИЕ", bold=True)
    builder.add_raw(200, 85, "по курсовому проекту")
    assignment_fields = (
        ("Специальность", "1-40 01 01"),
        ("Тема работы", "Решатель задач"),
        ("Срок сдачи", "05.12.2026"),
        ("Содержание пояснительной записки", "Введение 1 Анализ Заключение"),
        ("Дата выдачи задания", "12.09.2026"),
        ("Куратор", "Петров П. П."),
        ("Задание принял", "Иванов И. И."),
    )
    for index, (label, value) in enumerate(assignment_fields):
        builder.add_raw(50, 130 + index * 35, label)
        builder.add_raw(320, 130 + index * 35, value)

    builder.new_page()
    builder.add_raw(200, 60, "КАЛЕНДАРНЫЙ ПЛАН", bold=True)
    builder.add_raw(50, 120, "1 Подбор литературы 10 12.09-20.09")
    builder.add_raw(50, 700, "Дата выдачи задания: 12.09.2026")

    builder.new_page()
    builder.add_raw(200, 60, "СОДЕРЖАНИЕ", bold=True)
    for index, (title, number) in enumerate(
        (
            ("Введение", "6"),
            ("1 Анализ предметной области", "7"),
            ("1.1 Характеристика", "7"),
            ("Заключение", "20"),
        )
    ):
        builder.add_raw(80, 120 + index * 28, title)
        builder.add_raw(480, 120 + index * 28, number)

    builder.new_page()
    builder.add_raw(60, 60, "ПЕРЕЧЕНЬ УСЛОВНЫХ ОБОЗНАЧЕНИЙ", bold=True)
    builder.add_raw(60, 110, "БД — база данных;")

    path = builder.save(tmp_path / "columns.pdf")
    document = extract_pdf(path, "columns.pdf")

    assert [(page.number, page.role.value) for page in document.pages] == [
        (1, "title"),
        (2, "assignment"),
        (3, "assignment"),
        (4, "toc"),
        (5, "abbreviations"),
    ]
    assert "Специальность 1-40 01 01 Тема работы Решатель задач" in document.pages[1].text
    findings = _ids(RULES.apply(document))
    assert "STR-ASSIGN-001" not in findings
    assert "STR-TOC-001" not in findings


def test_printed_page_numbers_are_used_for_locations(tmp_path):
    builder = PdfBuilder()
    builder.add("1 АНАЛИЗ", bold=True)
    builder.add("Текст раздела.")
    builder.add_raw(290, 800, "7")
    builder.new_page()
    builder.y = 100
    builder.add("2 ПРОЕКТИРОВАНИЕ", bold=True)
    builder.add("Текст раздела.")
    builder.add_raw(290, 800, "8")
    path = builder.save(tmp_path / "numbered.pdf")

    document = extract_pdf(path, "numbered.pdf")
    assert [page.printed_number for page in document.pages] == [7, 8]
    assert document.headings[0].location.page == 7
    assert document.headings[1].location.page == 8
    assert document.physical_page_count == 2


def test_unnumbered_front_page_does_not_inflate_page_count(tmp_path):
    builder = PdfBuilder()
    builder.add("ПОЯСНИТЕЛЬНАЯ ЗАПИСКА", bold=True)
    builder.add("на тему: Решатель задач")
    builder.new_page()
    builder.y = 100
    builder.add("ЗАДАНИЕ", bold=True)
    builder.add("Специальность 1-40 01 01")
    builder.add("Тема работы: Решатель задач")
    builder.add("Срок сдачи: 05.12.2026")
    builder.add("Содержание пояснительной записки: Введение 1 Анализ Заключение")
    builder.add("Дата выдачи задания: 12.09.2026")
    builder.add("Куратор: Петров П. П.")
    builder.add("Задание принял: Иванов И. И.")
    builder.new_page()
    builder.y = 100
    builder.add("КАЛЕНДАРНЫЙ ПЛАН", bold=True)
    builder.add("Дата выдачи задания: 12.09.2026")
    builder.add_raw(290, 800, "2")
    builder.new_page()
    builder.y = 100
    builder.add("ВВЕДЕНИЕ", bold=True)
    builder.add("Текст.")
    builder.add_raw(290, 800, "3")
    path = builder.save(tmp_path / "front-numbering.pdf")

    document = extract_pdf(path, "front-numbering.pdf")
    assert document.physical_page_count == 4
    assert document.page_count == 3
    assert [(page.number, page.role.value) for page in document.pages] == [
        (1, "title"),
        (2, "assignment"),
        (3, "assignment"),
        (4, "body"),
    ]


def test_unnumbered_trailing_blank_page_is_not_counted(tmp_path):
    builder = PdfBuilder()
    builder.add("ВВЕДЕНИЕ", bold=True)
    builder.add("Текст.")
    builder.add_raw(290, 800, "1")
    builder.new_page()
    path = builder.save(tmp_path / "trailing-blank.pdf")

    document = extract_pdf(path, "trailing-blank.pdf")
    assert document.physical_page_count == 2
    assert document.page_count == 1


def test_bibliography_ignores_toc_entry(tmp_path):
    """Строка «Список источников» в содержании не должна задавать страницу списка."""
    builder = PdfBuilder()
    builder.add("СОДЕРЖАНИЕ", bold=True)
    builder.add_raw(80, 120, "Введение")
    builder.add_raw(480, 120, "5")
    builder.add_raw(80, 150, "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ")
    builder.add_raw(480, 150, "2")

    builder.new_page()
    builder.y = 100
    builder.add("СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ", bold=True)
    for index in range(1, 4):
        builder.add(f"[{index}] Автор {index}. Книга. – М. : Наука, 2020.")
    builder.add_raw(290, 800, "2")
    path = builder.save(tmp_path / "toc-bibliography.pdf")

    document = extract_pdf(path, "toc-bibliography.pdf")
    assert [entry.number for entry in document.bibliography] == [1, 2, 3]
    assert all(entry.location.page == 2 for entry in document.bibliography)
    findings = [
        finding
        for finding in RULES.apply(document)
        if finding.rule_id == "BIB-MIN-001"
    ]
    assert findings and findings[0].location.page == 2


def test_abbreviations_page_is_not_swallowed_by_toc(tmp_path):
    builder = PdfBuilder()
    builder.add("СОДЕРЖАНИЕ", bold=True)
    for index in range(3):
        builder.add(f"{index + 1} Раздел ..... {index + 10}")
    builder.new_page()
    builder.y = 100
    builder.add("ПЕРЕЧЕНЬ УСЛОВНЫХ ОБОЗНАЧЕНИЙ", bold=True)
    for index, row in enumerate(("АИС 1", "БД 2", "API 3")):
        builder.add_raw(60, 160 + index * 24, row)
    path = builder.save(tmp_path / "abbrev-after-toc.pdf")

    document = extract_pdf(path, "abbrev-after-toc.pdf")
    assert document.pages[1].role.value == "abbreviations"
    assert "STR-ABBREV-001" not in _ids(RULES.apply(document))


def test_bibliography_without_heading_uses_last_entry_block(tmp_path):
    builder = PdfBuilder()
    builder.add("ВВЕДЕНИЕ", bold=True)
    builder.add("Текст.")
    builder.new_page()
    builder.y = 100
    for index in range(1, 4):
        builder.add(f"[{index}] Автор {index}. Книга. – М. : Наука, 2020.")
    builder.add_raw(290, 800, "2")
    path = builder.save(tmp_path / "bibliography-tail.pdf")

    document = extract_pdf(path, "bibliography-tail.pdf")
    assert [entry.number for entry in document.bibliography] == [1, 2, 3]
    assert all(entry.location.page == 2 for entry in document.bibliography)
    findings = [
        finding
        for finding in RULES.apply(document)
        if finding.rule_id == "BIB-MIN-001"
    ]
    assert findings and findings[0].location.page == 2
