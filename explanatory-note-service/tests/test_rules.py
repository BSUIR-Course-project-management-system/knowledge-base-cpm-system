from __future__ import annotations

import json

import pytest

from app.config import DEFAULT_RULES_PATH
from app.core.exceptions import RulesLoadError
from app.note_checker.rules import catalog
from app.note_checker.rules.engine import RuleIndex, load_rule_set
from app.note_checker.rules.schema import Category, RuleStatus


@pytest.fixture(scope="module")
def rule_set():
    return load_rule_set(DEFAULT_RULES_PATH)


def _minimal_rule(**overrides) -> dict:
    rule = {
        "rule_id": "BIB-TEST-001",
        "category": "bibliography",
        "element_types": ["bibliography_entry"],
        "description": "Тестовое правило",
        "requirement_ref": "СТП 01-2024, п. 2.8.5",
        "severity": "error",
        "ambiguous": False,
        "check": {"type": "bibliography_min_items", "params": {"min_items": 10}},
    }
    rule.update(overrides)
    return rule


def _rule_set_payload(*rules) -> dict:
    return {
        "rule_set_id": "test-set",
        "version": "1.0.0",
        "source_documents": [{"title": "Тест", "revision": "1"}],
        "rules": list(rules or [_minimal_rule()]),
    }


def test_default_rule_set_loads(rule_set):
    assert rule_set.rule_set_id == "stp-01-2024"
    assert rule_set.version == "2.2.0"
    assert len(rule_set.source_documents) == 2
    assert len(rule_set.rules) == 9


def test_active_categories(rule_set):
    assert {rule.category for rule in rule_set.rules} == {
        Category.structure,
        Category.bibliography,
        Category.spelling,
    }


def test_every_rule_has_traceable_requirement(rule_set):
    for rule in rule_set.rules:
        assert rule.requirement_ref.strip()
        assert rule.description.strip()
        assert rule.check.type in catalog.CHECK_TYPES


def test_ambiguous_rules_are_flagged(rule_set):
    ambiguous = {rule.rule_id for rule in rule_set.rules if rule.ambiguous}
    assert ambiguous == {"BIB-GOST-001", "SPL-TEXT-001"}


def test_unknown_check_type_is_rejected(tmp_path):
    path = tmp_path / "rules.json"
    rule = _minimal_rule(check={"type": "telepathy", "params": {}})
    path.write_text(json.dumps(_rule_set_payload(rule), ensure_ascii=False), "utf-8")
    with pytest.raises(RulesLoadError, match="неизвестный тип проверки"):
        load_rule_set(path)


def test_duplicate_rule_ids_are_rejected(tmp_path):
    path = tmp_path / "rules.json"
    payload = _rule_set_payload(_minimal_rule(), _minimal_rule())
    path.write_text(json.dumps(payload, ensure_ascii=False), "utf-8")
    with pytest.raises(RulesLoadError, match="повторяющиеся rule_id"):
        load_rule_set(path)


def test_missing_requirement_ref_is_rejected(tmp_path):
    path = tmp_path / "rules.json"
    rule = _minimal_rule(requirement_ref="")
    path.write_text(json.dumps(_rule_set_payload(rule), ensure_ascii=False), "utf-8")
    with pytest.raises(RulesLoadError, match="не соответствует схеме"):
        load_rule_set(path)


def test_broken_json_is_reported_in_russian(tmp_path):
    path = tmp_path / "rules.json"
    path.write_text("{not json", "utf-8")
    with pytest.raises(RulesLoadError, match="не является корректным JSON"):
        load_rule_set(path)


def test_missing_file_is_reported(tmp_path):
    with pytest.raises(RulesLoadError, match="Не удалось прочитать"):
        load_rule_set(tmp_path / "absent.json")


def test_index_groups_rules_by_category(rule_set):
    index = RuleIndex(rule_set)
    bibliography_rules = index.rules_for(Category.bibliography)
    assert {rule.rule_id for rule in bibliography_rules} >= {"BIB-MIN-001"}
    assert [rule.rule_id for rule in bibliography_rules] == sorted(
        rule.rule_id for rule in bibliography_rules
    )


def test_all_rules_are_active(rule_set):
    view = RuleIndex(rule_set).view()
    assert all(rule.status is RuleStatus.active for rule in view.rules)


def test_catalog_matches_checker_registry():
    from app.note_checker.checkers.registry import CHECKERS

    assert set(CHECKERS) == set(catalog.IMPLEMENTED_CHECK_TYPES)


def test_rules_endpoint_returns_compact_set(client):
    response = client.get("/rules/rules")
    assert response.status_code == 200
    payload = response.json()
    assert payload["version"] == "2.2.0"
    assert len(payload["rules"]) == 9
    assert {rule["rule_id"] for rule in payload["rules"]} >= {
        "STR-ASSIGN-001",
        "STR-TOC-001",
        "STR-ABBREV-002",
        "BIB-MIN-001",
        "SPL-TEXT-001",
    }
