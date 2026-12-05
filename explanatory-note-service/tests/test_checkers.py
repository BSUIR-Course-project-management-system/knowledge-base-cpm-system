from __future__ import annotations

from app.config import DEFAULT_RULES_PATH
from app.note_checker.model import (
    DocumentModel,
    PageRole,
    PageText,
    SourceType,
)
from app.note_checker.rules.engine import RuleIndex, load_rule_set
from note_helpers import bibliography

RULES = RuleIndex(load_rule_set(DEFAULT_RULES_PATH))


def page(number: int, text: str, role: PageRole) -> PageText:
    return PageText(number=number, text=text, role=role)


TITLE_TEXT = "ПОЯСНИТЕЛЬНАЯ ЗАПИСКА на тему: Решатель задач"

ASSIGNMENT_TEXT = (
    "ЗАДАНИЕ по курсовому проекту. "
    "Специальность 1-11-1111-01. "
    "1. Тема работы: Решатель задач. "
    "2. Срок сдачи: 05.12.2026. "
    "4. Содержание пояснительной записки: Введение 1 Анализ Заключение. "
    "Дата выдачи задания: 12.09.2026. "
    "Куратор: Петров П. П. "
    "Задание принял: Иванов И. И."
)

TOC_TEXT = (
    "СОДЕРЖАНИЕ Введение ..... 5 "
    "1 Анализ ..... 7 "
    "1.1 Характеристика ..... 7 "
    "Заключение ..... 20"
)

ABBREV_TEXT = (
    "ПЕРЕЧЕНЬ УСЛОВНЫХ ОБОЗНАЧЕНИЙ "
    "БД — база данных; "
    "API — программный интерфейс."
)


def document(
    *,
    title_text: str = TITLE_TEXT,
    assignment_text: str = ASSIGNMENT_TEXT,
    toc_text: str = TOC_TEXT,
    abbrev_text: str = ABBREV_TEXT,
    assignment_pages: int = 2,
    toc_pages: int = 1,
    bibliographies: int = 10,
) -> DocumentModel:
    pages = [page(1, title_text, PageRole.title)]
    for index in range(assignment_pages):
        pages.append(page(2 + index, assignment_text, PageRole.assignment))
    next_page = 2 + assignment_pages
    if abbrev_text:
        pages.append(page(next_page, abbrev_text, PageRole.abbreviations))
        next_page += 1
    for index in range(toc_pages):
        pages.append(page(next_page + index, toc_text, PageRole.toc))
    return DocumentModel(
        source_type=SourceType.pdf,
        pages=pages,
        bibliography=bibliography(bibliographies),
    )


def ids(findings) -> list[str]:
    return [finding.rule_id for finding in findings]


def test_valid_front_matter_and_bibliography_has_no_findings():
    assert RULES.apply(document()) == []


def test_assignment_must_have_two_pages():
    assert "STR-ASSIGN-001" in ids(RULES.apply(document(assignment_pages=1)))


def test_assignment_missing_conclusion_is_reported():
    text = ASSIGNMENT_TEXT.replace("Заключение", "")
    assert "STR-ASSIGN-002" in ids(RULES.apply(document(assignment_text=text)))


def test_toc_must_fit_one_page():
    assert "STR-TOC-001" in ids(RULES.apply(document(toc_pages=2)))


def test_toc_third_level_is_reported():
    text = TOC_TEXT + " 1.1.1 Слишком глубокий пункт ..... 8"
    assert "STR-TOC-002" in ids(RULES.apply(document(toc_text=text)))


def test_empty_abbreviations_are_reported():
    findings = RULES.apply(document(abbrev_text="ПЕРЕЧЕНЬ УСЛОВНЫХ ОБОЗНАЧЕНИЙ"))
    assert "STR-ABBREV-001" in ids(findings)


def test_abbreviations_may_be_absent():
    findings = RULES.apply(document(abbrev_text=""))
    assert findings == []
    assert "STR-ABBREV-002" not in ids(findings)


def test_abbreviations_must_be_on_fourth_page():
    model = document()
    for page in model.pages:
        if page.role is PageRole.abbreviations:
            page.number = 5
            page.printed_number = 5
    assert "STR-ABBREV-002" in ids(RULES.apply(model))


def test_bibliography_minimum():
    assert "BIB-MIN-001" in ids(RULES.apply(document(bibliographies=8)))


def test_gost_incomplete_entry_is_manual():
    model = document()
    model.bibliography[0].text = "Иванов И. И. Книга без выходных данных."
    findings = [
        finding
        for finding in RULES.apply(model)
        if finding.rule_id == "BIB-GOST-001"
    ]
    assert findings and findings[0].needs_manual_review is True


def test_findings_are_sorted_and_versioned():
    model = document(toc_pages=2)
    model.bibliography = model.bibliography[:3]
    first = RULES.apply(model)
    second = RULES.apply(model)
    assert [finding.model_dump() for finding in first] == [
        finding.model_dump() for finding in second
    ]
    keys = [(finding.location.order, finding.rule_id) for finding in first]
    assert keys == sorted(keys)
    assert all(finding.rule_set_version == "stp-01-2024@2.2.0" for finding in first)
