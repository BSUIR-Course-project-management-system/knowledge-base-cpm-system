from unittest.mock import MagicMock

import deep_translator
import numpy as np

from app.core.config import settings
from app.services import embedding_service, openalex_client, search_service


class TestSearchService:

    def test_translate_query_returns_latin_as_is(self):
        assert search_service.translate_query("machine learning") == "machine learning"

    def test_translate_query_translates_cyrillic(self, monkeypatch):
        fake = MagicMock()
        fake.return_value.translate.return_value = "  translated  "
        monkeypatch.setattr(deep_translator, "GoogleTranslator", fake)

        assert search_service.translate_query("машинное обучение") == "translated"

    def test_translate_query_returns_original_on_empty_translation(self, monkeypatch):
        fake = MagicMock()
        fake.return_value.translate.return_value = "   "

        monkeypatch.setattr(deep_translator, "GoogleTranslator", fake)

        assert search_service.translate_query("машинное") == "машинное"

    def test_translate_query_returns_original_on_none_translation(self, monkeypatch):
        fake = MagicMock()
        fake.return_value.translate.return_value = None

        monkeypatch.setattr(deep_translator, "GoogleTranslator", fake)

        assert search_service.translate_query("машинное") == "машинное"

    def test_translate_query_returns_original_on_exception(self, monkeypatch):
        fake = MagicMock()
        fake.return_value.translate.side_effect = RuntimeError("net down")

        monkeypatch.setattr(deep_translator, "GoogleTranslator", fake)

        assert search_service.translate_query("машинное") == "машинное"

    def test_dedup_key_uses_doi_lowercase(self):
        assert search_service._dedup_key({"doi": "10.1/ABC", "title": "X"}) == "10.1/abc"

    def test_dedup_key_uses_normalized_title_when_no_doi(self):
        assert search_service._dedup_key({"title": "Hello, World!"}) == "helloworld"

    def test_dedup_key_normalizes_cyrillic_title(self):
        assert search_service._dedup_key({"title": "Привет, мир!"}) == "приветмир"

    def test_dedup_key_falls_back_to_openalex_id(self):
        assert search_service._dedup_key({"openalex_id": "W1"}) == "W1"

    def test_dedup_key_empty_when_nothing(self):
        assert search_service._dedup_key({}) == ""

    def test_text_for_embedding_title_only(self):
        assert search_service._text_for_embedding({"title": "T"}) == "T"

    def test_text_for_embedding_repeats_title_with_abstract(self):
        assert (
                search_service._text_for_embedding({"title": "T", "abstract": "A"})
                == "T. T. A"
        )

    def test_text_for_embedding_empty_paper(self):
        assert search_service._text_for_embedding({}) == ""

    def test_search_papers_returns_empty_for_blank_query(self):
        assert search_service.search_papers("") == []
        assert search_service.search_papers("   ") == []

    def test_search_papers_returns_empty_when_no_candidates(self, monkeypatch):
        monkeypatch.setattr(search_service, "translate_query", lambda q: q)
        monkeypatch.setattr(search_service, "search_works", lambda q, lim: [])
        encode = MagicMock()
        monkeypatch.setattr(search_service, "encode_texts", encode)

        assert search_service.search_papers("q") == []
        encode.assert_not_called()

    def test_search_papers_returns_empty_when_all_keys_empty(self, monkeypatch):
        monkeypatch.setattr(search_service, "translate_query", lambda q: q)
        monkeypatch.setattr(
            search_service, "search_works",
            lambda q, lim: [{"title": "", "openalex_id": ""}],
        )
        encode = MagicMock(return_value=np.zeros((0, 2)))
        monkeypatch.setattr(search_service, "encode_texts", encode)

        assert search_service.search_papers("q") == []
        encode.assert_not_called()

    def test_search_papers_searches_original_and_translation(self, monkeypatch):
        monkeypatch.setattr(search_service, "translate_query", lambda q: "translated")
        calls = []
        monkeypatch.setattr(
            search_service, "search_works",
            lambda q, lim: calls.append(q) or [],
        )
        monkeypatch.setattr(
            search_service, "encode_texts",
            lambda texts: np.ones((len(texts), 2)),
        )

        search_service.search_papers("original")

        assert calls == ["original", "translated"]

    def test_search_papers_dedups_identical_variants(self, monkeypatch):
        monkeypatch.setattr(search_service, "translate_query", lambda q: q)
        calls = []
        monkeypatch.setattr(
            search_service, "search_works",
            lambda q, lim: calls.append(q) or [],
        )
        monkeypatch.setattr(
            search_service, "encode_texts",
            lambda texts: np.ones((len(texts), 2)),
        )

        search_service.search_papers("query")

        assert calls == ["query"]

    def test_search_papers_dedups_by_doi_keeping_longer_abstract(self, monkeypatch):
        monkeypatch.setattr(search_service, "translate_query", lambda q: q)
        monkeypatch.setattr(search_service, "search_works", lambda q, lim: [
            {"doi": "10.1/A", "title": "T", "abstract": "short"},
            {"doi": "10.1/a", "title": "T2", "abstract": "longer abstract"},
        ])
        monkeypatch.setattr(
            search_service, "encode_texts",
            lambda texts: np.ones((len(texts), 2)),
        )

        papers = search_service.search_papers("q")

        assert len(papers) == 1
        assert papers[0]["abstract"] == "longer abstract"

    def test_search_papers_dedups_by_title_without_doi(self, monkeypatch):
        monkeypatch.setattr(search_service, "translate_query", lambda q: q)
        monkeypatch.setattr(search_service, "search_works", lambda q, lim: [
            {"title": "Hello, World!", "abstract": ""},
            {"title": "hello world", "abstract": ""},
        ])
        monkeypatch.setattr(
            search_service, "encode_texts",
            lambda texts: np.ones((len(texts), 2)),
        )

        assert len(search_service.search_papers("q")) == 1

    def test_search_papers_keeps_first_when_abstracts_equal_length(self, monkeypatch):
        monkeypatch.setattr(search_service, "translate_query", lambda q: q)
        monkeypatch.setattr(search_service, "search_works", lambda q, lim: [
            {"doi": "10.1/a", "title": "first", "abstract": "abc"},
            {"doi": "10.1/a", "title": "second", "abstract": "xyz"},
        ])
        monkeypatch.setattr(
            search_service, "encode_texts",
            lambda texts: np.ones((len(texts), 2)),
        )

        papers = search_service.search_papers("q")

        assert len(papers) == 1
        assert papers[0]["title"] == "first"

    def test_search_papers_sorts_by_relevance_descending(self, monkeypatch):
        monkeypatch.setattr(search_service, "translate_query", lambda q: q)
        monkeypatch.setattr(search_service, "search_works", lambda q, lim: [
            {"title": "low"}, {"title": "high"}, {"title": "mid"},
        ])
        query_vectors = np.array([[1.0, 0.0]])
        paper_vectors = np.array([
            [0.1, 0.9],
            [0.9, 0.1],
            [0.5, 0.5],
        ])
        calls = iter([query_vectors, paper_vectors])
        monkeypatch.setattr(search_service, "encode_texts", lambda texts: next(calls))

        papers = search_service.search_papers("q")

        assert [p["title"] for p in papers] == ["high", "mid", "low"]

    def test_search_papers_uses_max_similarity_across_variants(self, monkeypatch):
        monkeypatch.setattr(search_service, "translate_query", lambda q: "translated")
        monkeypatch.setattr(
            search_service, "search_works",
            lambda q, lim: [{"title": "p"}],
        )
        calls = iter([
            np.array([[1.0, 0.0], [0.0, 1.0]]),
            np.array([[0.0, 1.0]]),
        ])
        monkeypatch.setattr(search_service, "encode_texts", lambda texts: next(calls))

        papers = search_service.search_papers("original")

        assert papers[0]["relevance"] == 1.0

    def test_search_papers_relevance_is_rounded_to_4_decimals(self, monkeypatch):
        monkeypatch.setattr(search_service, "translate_query", lambda q: q)
        monkeypatch.setattr(
            search_service, "search_works",
            lambda q, lim: [{"title": "p"}],
        )
        calls = iter([
            np.array([[1.0, 0.0]]),
            np.array([[0.123456789, 0.5]]),
        ])
        monkeypatch.setattr(search_service, "encode_texts", lambda texts: next(calls))

        papers = search_service.search_papers("q")

        assert papers[0]["relevance"] == 0.1235

    def test_search_papers_relevance_is_float(self, monkeypatch):
        monkeypatch.setattr(search_service, "translate_query", lambda q: q)
        monkeypatch.setattr(
            search_service, "search_works",
            lambda q, lim: [{"title": "p"}],
        )
        calls = iter([
            np.array([[1.0, 0.0]]),
            np.array([[0.5, 0.5]]),
        ])
        monkeypatch.setattr(search_service, "encode_texts", lambda texts: next(calls))

        relevance = search_service.search_papers("q")[0]["relevance"]
        assert isinstance(relevance, float)

    def test_search_papers_respects_limit(self, monkeypatch):
        monkeypatch.setattr(search_service, "translate_query", lambda q: q)
        monkeypatch.setattr(
            search_service, "search_works",
            lambda q, lim: [{"title": f"t{i}"} for i in range(10)],
        )
        monkeypatch.setattr(
            search_service, "encode_texts",
            lambda texts: np.ones((len(texts), 2)),
        )

        assert len(search_service.search_papers("q", limit=3)) == 3

    def test_search_papers_uses_title_repeated_in_embedding_input(self, monkeypatch):
        monkeypatch.setattr(search_service, "translate_query", lambda q: q)
        monkeypatch.setattr(search_service, "search_works", lambda q, lim: [
            {"title": "Hello", "abstract": "World"},
        ])
        captured = []

        def fake_encode(texts):
            captured.append(list(texts))
            return np.ones((len(texts), 2))

        monkeypatch.setattr(search_service, "encode_texts", fake_encode)

        search_service.search_papers("q")

        assert captured == [["q"], ["Hello. Hello. World"]]

    def test_translate_query_handles_yo(self, monkeypatch):
        captured = []

        class FakeTranslator:
            def __init__(self, source, target):
                pass

            def translate(self, text):
                captured.append(text)
                return "ok"

        import deep_translator
        monkeypatch.setattr(deep_translator, "GoogleTranslator", FakeTranslator)

        search_service.translate_query("ёжик")
        assert captured == ["ёжик"]

    def test_search_papers_candidate_limit_clamped_upper(self, monkeypatch):
        monkeypatch.setattr(settings, "CANDIDATE_LIMIT", 500)
        monkeypatch.setattr(search_service, "translate_query", lambda q: q)
        captured = {}

        def fake_search(q, lim):
            captured["lim"] = lim
            return []

        monkeypatch.setattr(search_service, "search_works", fake_search)

        search_service.search_papers("q", limit=10)
        assert captured["lim"] == 100

    def test_search_papers_candidate_limit_at_least_limit(self, monkeypatch):
        monkeypatch.setattr(settings, "CANDIDATE_LIMIT", 5)
        monkeypatch.setattr(search_service, "translate_query", lambda q: q)
        captured = {}

        def fake_search(q, lim):
            captured["lim"] = lim
            return []

        monkeypatch.setattr(search_service, "search_works", fake_search)

        search_service.search_papers("q", limit=10)
        assert captured["lim"] == 10
