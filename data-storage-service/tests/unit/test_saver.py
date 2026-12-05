import json
from pathlib import Path

import pytest

from app.core.exceptions import SaveError
from app.storage_module.saver import ISaver, JsonSaver


class TestISaver:
    def test_is_abstract(self) -> None:
        with pytest.raises(TypeError):
            ISaver()

    def test_concrete_subclass_works(self) -> None:
        class ConcreteSaver(ISaver):
            def save(self, file_path: str, data: dict) -> None:
                return None

        assert ConcreteSaver().save("path", {}) is None


class TestJsonSaver:
    def test_defaults(self) -> None:
        saver = JsonSaver()

        assert saver._encoding == "utf-8"
        assert saver._indent == 2
        assert saver._ensure_ascii is False

    def test_custom_parameters(self) -> None:
        saver = JsonSaver(encoding="cp1251", indent=4, ensure_ascii=True)

        assert saver._encoding == "cp1251"
        assert saver._indent == 4
        assert saver._ensure_ascii is True

    def test_saves_dict_and_creates_parent_directory(
        self, tmp_path: Path
    ) -> None:
        path = tmp_path / "nested" / "output.json"

        JsonSaver().save(str(path), {"key": "value"})

        assert json.loads(path.read_text(encoding="utf-8")) == {"key": "value"}

    def test_saves_cyrillic_without_escaping(self, tmp_path: Path) -> None:
        path = tmp_path / "cyrillic.json"

        JsonSaver().save(str(path), {"тема": "Разработка ИИ"})

        assert "Разработка ИИ" in path.read_text(encoding="utf-8")

    def test_uses_requested_indent(self, tmp_path: Path) -> None:
        path = tmp_path / "indented.json"

        JsonSaver(indent=4).save(str(path), {"key": "value"})

        assert "\n    \"key\"" in path.read_text(encoding="utf-8")

    def test_serialization_error_raises_and_keeps_old_file(
        self, tmp_path: Path
    ) -> None:
        path = tmp_path / "data.json"
        path.write_text('{"old": true}', encoding="utf-8")

        with pytest.raises(SaveError):
            JsonSaver().save(str(path), {"bad": {1, 2, 3}})

        assert json.loads(path.read_text(encoding="utf-8")) == {"old": True}

    def test_directory_instead_of_file_raises(self, tmp_path: Path) -> None:
        target = tmp_path / "target"
        target.mkdir()

        with pytest.raises(SaveError):
            JsonSaver().save(str(target), {"key": "value"})
