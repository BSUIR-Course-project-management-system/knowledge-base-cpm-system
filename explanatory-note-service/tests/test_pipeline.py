"""Сквозные проверки: извлечение -> компактный набор правил."""

from __future__ import annotations

from app.config import DEFAULT_RULES_PATH
from app.note_checker.extraction.tex_cleaner import extract_tex, merge_tex_documents
from app.note_checker.rules.engine import RuleIndex, load_rule_set
from test_tex_extraction import SAMPLE

RULES = RuleIndex(load_rule_set(DEFAULT_RULES_PATH))


def _ids(findings) -> list[str]:
    return [finding.rule_id for finding in findings]


def test_tex_pipeline_is_deterministic_and_checks_bibliography():
    document = extract_tex(SAMPLE, "note.tex")
    first = RULES.apply(document)
    second = RULES.apply(extract_tex(SAMPLE, "note.tex"))

    assert [finding.model_dump() for finding in first] == [
        finding.model_dump() for finding in second
    ]
    assert "BIB-MIN-001" in _ids(first)  # два источника вместо десяти
    assert all(finding.rule_set_version == "stp-01-2024@2.2.0" for finding in first)


def test_multifile_pipeline_keeps_locations_and_order():
    first = extract_tex(r"\section{1 АНАЛИЗ}Текст.", "10-analysis.tex")
    second = extract_tex(r"\section{2 ПРОЕКТИРОВАНИЕ}Текст.", "20-design.tex")
    document = merge_tex_documents([first, second])

    findings = RULES.apply(document)
    assert "BIB-MIN-001" in _ids(findings)
    assert [heading.location.file for heading in document.headings] == [
        "10-analysis.tex",
        "20-design.tex",
    ]
