from unittest.mock import MagicMock

import numpy as np
import pytest
import torch

from app.core.config import settings
from app.services import embedding_service


class TestEmbeddingService:

    def test_select_device_prefers_mps(self, monkeypatch):
        monkeypatch.setattr(torch.backends.mps, "is_available", lambda: True)
        monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
        assert embedding_service.select_device() == "mps"

    def test_select_device_uses_cuda_when_mps_unavailable(self, monkeypatch):
        monkeypatch.setattr(torch.backends.mps, "is_available", lambda: False)
        monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
        assert embedding_service.select_device() == "cuda"

    def test_select_device_falls_back_to_cpu(self, monkeypatch):
        monkeypatch.setattr(torch.backends.mps, "is_available", lambda: False)
        monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
        assert embedding_service.select_device() == "cpu"

    def test_get_model_caches_within_process(self, monkeypatch):
        embedding_service.get_model.cache_clear()
        fake_st = MagicMock()
        monkeypatch.setattr(embedding_service, "SentenceTransformer", fake_st)
        monkeypatch.setattr(embedding_service, "select_device", lambda: "cpu")
        try:
            first = embedding_service.get_model()
            second = embedding_service.get_model()
        finally:
            embedding_service.get_model.cache_clear()

        assert first is second
        fake_st.assert_called_once_with(settings.MODEL_NAME, device="cpu")

    def test_get_model_uses_selected_device(self, monkeypatch):
        embedding_service.get_model.cache_clear()
        fake_st = MagicMock()
        monkeypatch.setattr(embedding_service, "SentenceTransformer", fake_st)
        monkeypatch.setattr(embedding_service, "select_device", lambda: "mps")
        try:
            embedding_service.get_model()
        finally:
            embedding_service.get_model.cache_clear()

        fake_st.assert_called_once_with(settings.MODEL_NAME, device="mps")

    def test_get_model_logs_model_and_device(self, monkeypatch):
        embedding_service.get_model.cache_clear()
        monkeypatch.setattr(embedding_service, "SentenceTransformer", MagicMock())
        monkeypatch.setattr(embedding_service, "select_device", lambda: "cpu")
        info = MagicMock()
        monkeypatch.setattr(embedding_service.logger, "info", info)
        try:
            embedding_service.get_model()
        finally:
            embedding_service.get_model.cache_clear()

        info.assert_called_once()
        assert settings.MODEL_NAME in info.call_args.args
        assert "cpu" in info.call_args.args

    def test_encode_texts_passes_all_options(self, monkeypatch):
        fake_model = MagicMock()
        fake_model.encode.return_value = np.zeros((2, 3))
        monkeypatch.setattr(embedding_service, "get_model", lambda: fake_model)

        embedding_service.encode_texts(["a", "b"])

        args, kwargs = fake_model.encode.call_args
        assert args[0] == ["a", "b"]
        assert kwargs == {
            "batch_size": 32,
            "show_progress_bar": False,
            "normalize_embeddings": True,
            "convert_to_numpy": True,
        }

    def test_encode_texts_returns_model_output_unchanged(self, monkeypatch):
        expected = np.array([[0.6, 0.8]])
        fake_model = MagicMock()
        fake_model.encode.return_value = expected
        monkeypatch.setattr(embedding_service, "get_model", lambda: fake_model)

        assert embedding_service.encode_texts(["x"]) is expected

    def test_encode_texts_calls_get_model_once(self, monkeypatch):
        fake_model = MagicMock()
        fake_model.encode.return_value = np.zeros((1, 2))
        get_model = MagicMock(return_value=fake_model)
        monkeypatch.setattr(embedding_service, "get_model", get_model)

        embedding_service.encode_texts(["x"])

        get_model.assert_called_once()

    def test_encode_texts_preserves_input_order(self, monkeypatch):
        fake_model = MagicMock()
        fake_model.encode.return_value = np.zeros((3, 2))
        monkeypatch.setattr(embedding_service, "get_model", lambda: fake_model)
        texts = ["first", "second", "third"]

        embedding_service.encode_texts(texts)

        args, _ = fake_model.encode.call_args
        assert args[0] == texts