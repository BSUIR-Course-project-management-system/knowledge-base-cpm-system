import pytest
from fastapi.testclient import TestClient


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
