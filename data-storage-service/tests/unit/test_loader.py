import json
from pathlib import Path

import pytest

from app.core.exceptions import LoadError
from app.storage_module.loader import ILoader, JsonLoader


class TestILoader:
    def test_is_abstract(self) -> None:
        with pytest.raises(TypeError):
            ILoader()

    def test_concrete_subclass_works(self) -> None:
        class ConcreteLoader(ILoader):
            def load(self, file_path: str) -> dict:
                return {"key": "value"}

        assert ConcreteLoader().load("path") == {"key": "value"}


class TestJsonLoader:
    def test_default_encoding(self) -> None:
        assert JsonLoader()._encoding == "utf-8"

    def test_custom_encoding(self) -> None:
        assert JsonLoader(encoding="cp1251")._encoding == "cp1251"

    def test_loads_dict_with_cyrillic(self, tmp_path: Path) -> None:
        data = {"тема": "Разработка ИИ", "число": 42}
        path = tmp_path / "data.json"
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

        assert JsonLoader().load(str(path)) == data

    def test_loads_nested_dict(self, tmp_path: Path) -> None:
        data = {"outer": {"inner": [{"key": "value"}]}}
        path = tmp_path / "nested.json"
        path.write_text(json.dumps(data), encoding="utf-8")

        assert JsonLoader().load(str(path)) == data

    def test_missing_file_raises(self, tmp_path: Path) -> None:
        with pytest.raises(LoadError):
            JsonLoader().load(str(tmp_path / "missing.json"))

    def test_invalid_json_raises(self, tmp_path: Path) -> None:
        path = tmp_path / "broken.json"
        path.write_text("{not json", encoding="utf-8")

        with pytest.raises(LoadError):
            JsonLoader().load(str(path))

    def test_non_object_root_raises(self, tmp_path: Path) -> None:
        path = tmp_path / "list.json"
        path.write_text("[1, 2, 3]", encoding="utf-8")

        with pytest.raises(LoadError):
            JsonLoader().load(str(path))

    def test_directory_raises(self, tmp_path: Path) -> None:
        with pytest.raises(LoadError):
            JsonLoader().load(str(tmp_path))
