import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def reset_speller_checker():
    """Не оставляет открытый клиент Спеллера между тестами."""
    try:
        from app.note_checker.spelling.service import reset_checker
    except ImportError:  # модуль орфографии может быть удалён
        yield
        return
    reset_checker()
    yield
    reset_checker()


@pytest.fixture
def out_dir(tmp_path):
    return tmp_path / "out"


@pytest.fixture
def client(monkeypatch, out_dir):
    monkeypatch.setenv("OUTPUT_DIR", str(out_dir))
    # По умолчанию тесты не ходят в Яндекс Спеллер; точечно он подменяется.
    monkeypatch.setenv("SPELLCHECK_ENABLED", "false")
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client
