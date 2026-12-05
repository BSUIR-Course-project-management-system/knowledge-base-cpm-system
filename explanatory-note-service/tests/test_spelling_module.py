from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest

from app.config import DEFAULT_RULES_PATH
from app.note_checker import spelling as spelling_package
import app.note_checker.spelling.service as spelling_service_module
from app.note_checker.model import (
    DocumentModel,
    FragmentKind,
    Location,
    SourceType,
    TextFragment,
)
from app.note_checker.rules.engine import load_rule_set
from app.note_checker.spelling.base import SpellError
from app.note_checker.spelling.service import check_spelling
from app.note_checker.spelling.yandex import (
    SpellerUnavailable,
    YandexSpellerChecker,
)

RULES = load_rule_set(DEFAULT_RULES_PATH)
SPELL_RULE = next(rule for rule in RULES.rules if rule.rule_id == "SPL-TEXT-001")


class FakeChecker:
    def __init__(self, errors):
        self.errors = errors

    def check(self, text):
        return self.errors

    def close(self):
        pass


def _document(text: str) -> DocumentModel:
    return DocumentModel(
        source_type=SourceType.pdf,
        fragments=[
            TextFragment(
                text=text,
                location=Location(page=1, order=1),
                kind=FragmentKind.paragraph,
            )
        ],
    )


def test_spelling_returns_manual_finding(monkeypatch):
    text = "Ошипка в тексте."
    error = SpellError(pos=0, length=6, word="Ошипка", suggestions=("Ошибка",))
    monkeypatch.setattr(
        spelling_service_module, "get_checker", lambda: FakeChecker([error])
    )

    findings = check_spelling(_document(text), SPELL_RULE)

    assert len(findings) == 1
    assert findings[0].rule_id == "SPL-TEXT-001"
    assert "Ошипка" in findings[0].message
    assert findings[0].needs_manual_review is True


def test_spelling_dictionary_excludes_terms(monkeypatch):
    text = "БГУИР разрабатывает систему."
    error = SpellError(pos=0, length=5, word="БГУИР")
    monkeypatch.setattr(
        spelling_service_module, "get_checker", lambda: FakeChecker([error])
    )

    assert check_spelling(_document(text), SPELL_RULE) == []


def test_spelling_degrades_when_service_is_unavailable(monkeypatch):
    class BrokenChecker(FakeChecker):
        def check(self, text):
            raise SpellerUnavailable("нет сети")

    monkeypatch.setattr(
        spelling_service_module, "get_checker", lambda: BrokenChecker([])
    )

    assert check_spelling(_document("Ошипка в тексте."), SPELL_RULE) == []


def test_spelling_module_is_optional_and_registered():
    assert "spelling_external" in spelling_package.CHECKERS
    assert "spelling_external" in spelling_package.CHECK_TYPES


def test_get_checker_is_created_once_under_parallel_calls(monkeypatch):
    created = []

    def factory():
        checker = FakeChecker([])
        created.append(checker)
        # Расширяем окно гонки: без блокировки здесь появится второй клиент.
        time.sleep(0.05)
        return checker

    monkeypatch.setattr(spelling_service_module, "create_checker_from_env", factory)
    with ThreadPoolExecutor(max_workers=8) as pool:
        checkers = list(
            pool.map(lambda _: spelling_service_module.get_checker(), range(8))
        )

    assert len(created) == 1
    assert all(checker is created[0] for checker in checkers)


def test_reset_checker_closes_and_forgets_client():
    class ClosingChecker(FakeChecker):
        def __init__(self):
            super().__init__([])
            self.closed = False

        def close(self):
            self.closed = True

    checker = ClosingChecker()
    spelling_service_module._checker = checker
    spelling_service_module._checker_ready = True

    spelling_service_module.reset_checker()

    assert checker.closed is True
    assert spelling_service_module._checker is None
    assert spelling_service_module._checker_ready is False


def test_application_shutdown_closes_checker(monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import app

    class ClosingChecker(FakeChecker):
        def __init__(self):
            super().__init__([])
            self.closed = False

        def close(self):
            self.closed = True

    checker = ClosingChecker()
    monkeypatch.setattr(
        spelling_service_module, "create_checker_from_env", lambda: checker
    )

    with TestClient(app):
        assert spelling_service_module.get_checker() is checker

    assert checker.closed is True


def test_closed_client_reports_unavailable():
    checker = YandexSpellerChecker(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=[]))
    )
    checker.close()

    with pytest.raises(SpellerUnavailable):
        checker.check("Ошипка")
