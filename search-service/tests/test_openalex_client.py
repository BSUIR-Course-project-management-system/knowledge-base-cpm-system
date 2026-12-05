from unittest.mock import MagicMock

import requests

from app.core.config import settings
from app.services import openalex_client


class TestOpenAlexClient:

    def test_restore_abstract_returns_empty_for_none(self):
        assert openalex_client.restore_abstract(None) == ""

    def test_restore_abstract_returns_empty_for_empty_dict(self):
        assert openalex_client.restore_abstract({}) == ""

    def test_restore_abstract_sorts_by_position(self):
        inverted = {"world": [1], "Hello": [0]}
        assert openalex_client.restore_abstract(inverted) == "Hello world"

    def test_restore_abstract_handles_repeated_words(self):
        inverted = {"a": [0, 2], "b": [1]}
        assert openalex_client.restore_abstract(inverted) == "a b a"

    def test_restore_abstract_handles_unsorted_positions(self):
        inverted = {"c": [2], "a": [0], "b": [1]}
        assert openalex_client.restore_abstract(inverted) == "a b c"

    def _mock_session(self, monkeypatch, responses):
        session = MagicMock()
        session.get.side_effect = responses
        monkeypatch.setattr(openalex_client, "SESSION", session)
        monkeypatch.setattr(openalex_client.time, "sleep", lambda _: None)
        return session

    def test_request_json_returns_parsed_json(self, monkeypatch):
        monkeypatch.setattr(settings, "OPENALEX_RETRIES", 2)
        response = MagicMock(status_code=200)
        response.json.return_value = {"ok": True}
        self._mock_session(monkeypatch, [response])

        assert openalex_client._request_json({"search": "q"}) == {"ok": True}

    def test_request_json_adds_mailto(self, monkeypatch):
        monkeypatch.setattr(settings, "OPENALEX_RETRIES", 2)
        monkeypatch.setattr(settings, "OPENALEX_MAILTO", "me@example.com")
        response = MagicMock(status_code=200)
        response.json.return_value = {}
        session = self._mock_session(monkeypatch, [response])

        openalex_client._request_json({"search": "q"})

        _, kwargs = session.get.call_args
        assert kwargs["params"]["mailto"] == "me@example.com"

    def test_request_json_omits_mailto_when_unset(self, monkeypatch):
        monkeypatch.setattr(settings, "OPENALEX_RETRIES", 2)
        monkeypatch.setattr(settings, "OPENALEX_MAILTO", "")
        response = MagicMock(status_code=200)
        response.json.return_value = {}
        session = self._mock_session(monkeypatch, [response])

        openalex_client._request_json({"search": "q"})

        _, kwargs = session.get.call_args
        assert "mailto" not in kwargs["params"]

    def test_request_json_does_not_mutate_caller_params(self, monkeypatch):
        monkeypatch.setattr(settings, "OPENALEX_RETRIES", 2)
        monkeypatch.setattr(settings, "OPENALEX_MAILTO", "x@y.z")
        response = MagicMock(status_code=200)
        response.json.return_value = {}
        self._mock_session(monkeypatch, [response])

        params = {"search": "q"}
        openalex_client._request_json(params)
        assert "mailto" not in params

    def test_request_json_uses_configured_timeout(self, monkeypatch):
        monkeypatch.setattr(settings, "OPENALEX_RETRIES", 2)
        response = MagicMock(status_code=200)
        response.json.return_value = {}
        session = self._mock_session(monkeypatch, [response])

        openalex_client._request_json({"search": "q"})

        _, kwargs = session.get.call_args
        assert kwargs["timeout"] == settings.OPENALEX_TIMEOUT

    def test_request_json_retries_on_429_then_succeeds(self, monkeypatch):
        monkeypatch.setattr(settings, "OPENALEX_RETRIES", 2)
        r1 = MagicMock(status_code=429)
        r2 = MagicMock(status_code=200)
        r2.json.return_value = {"ok": True}
        session = self._mock_session(monkeypatch, [r1, r2])

        assert openalex_client._request_json({"search": "q"}) == {"ok": True}
        assert session.get.call_count == 2

    def test_request_json_retries_on_500_then_succeeds(self, monkeypatch):
        monkeypatch.setattr(settings, "OPENALEX_RETRIES", 2)
        r1 = MagicMock(status_code=500)
        r2 = MagicMock(status_code=200)
        r2.json.return_value = {"ok": True}
        self._mock_session(monkeypatch, [r1, r2])

        assert openalex_client._request_json({"search": "q"}) == {"ok": True}

    def test_request_json_retries_on_502_503_504(self, monkeypatch):
        monkeypatch.setattr(settings, "OPENALEX_RETRIES", 2)
        for code in (502, 503, 504):
            r1 = MagicMock(status_code=code)
            r2 = MagicMock(status_code=200)
            r2.json.return_value = {"code": code}
            monkeypatch.setattr(openalex_client, "SESSION", MagicMock())
            openalex_client.SESSION.get.side_effect = [r1, r2]
            monkeypatch.setattr(openalex_client.time, "sleep", lambda _: None)
            assert openalex_client._request_json({"search": "q"}) == {"code": code}

    def test_request_json_backoff_for_429(self, monkeypatch):
        monkeypatch.setattr(settings, "OPENALEX_RETRIES", 3)
        sleeps = []
        monkeypatch.setattr(openalex_client.time, "sleep", sleeps.append)
        r = MagicMock(status_code=200)
        r.json.return_value = {}
        self._mock_session(monkeypatch, [
            MagicMock(status_code=429),
            MagicMock(status_code=429),
            MagicMock(status_code=429),
            r,
        ])
        monkeypatch.setattr(openalex_client.time, "sleep", sleeps.append)

        openalex_client._request_json({"search": "q"})

        assert sleeps == [1, 2, 4]

    def test_request_json_backoff_for_500(self, monkeypatch):
        monkeypatch.setattr(settings, "OPENALEX_RETRIES", 3)
        sleeps = []
        r = MagicMock(status_code=200)
        r.json.return_value = {}
        self._mock_session(monkeypatch, [
            MagicMock(status_code=500),
            MagicMock(status_code=500),
            MagicMock(status_code=500),
            r,
        ])
        monkeypatch.setattr(openalex_client.time, "sleep", sleeps.append)

        openalex_client._request_json({"search": "q"})

        assert sleeps == [1, 2, 3]

    def test_request_json_gives_up_after_retries_on_500(self, monkeypatch):
        monkeypatch.setattr(settings, "OPENALEX_RETRIES", 2)
        responses = [MagicMock(status_code=500) for _ in range(3)]
        for r in responses:
            r.raise_for_status.side_effect = requests.HTTPError("boom")
        self._mock_session(monkeypatch, responses)

        assert openalex_client._request_json({"search": "q"}) is None

    def test_request_json_429_on_last_attempt_returns_none(self, monkeypatch):
        monkeypatch.setattr(settings, "OPENALEX_RETRIES", 2)
        responses = [MagicMock(status_code=429) for _ in range(3)]
        for r in responses:
            r.raise_for_status.side_effect = requests.HTTPError("too many")
        self._mock_session(monkeypatch, responses)

        assert openalex_client._request_json({"search": "q"}) is None

    def test_request_json_returns_none_on_network_error(self, monkeypatch):
        monkeypatch.setattr(settings, "OPENALEX_RETRIES", 2)
        self._mock_session(monkeypatch, requests.ConnectionError("down"))

        assert openalex_client._request_json({"search": "q"}) is None

    def test_request_json_retries_on_request_exception_then_succeeds(self, monkeypatch):
        monkeypatch.setattr(settings, "OPENALEX_RETRIES", 2)
        r = MagicMock(status_code=200)
        r.json.return_value = {"ok": True}
        self._mock_session(monkeypatch, [requests.ConnectionError("x"), r])

        assert openalex_client._request_json({"search": "q"}) == {"ok": True}

    def test_request_json_handles_invalid_json(self, monkeypatch):
        monkeypatch.setattr(settings, "OPENALEX_RETRIES", 2)
        responses = [MagicMock(status_code=200) for _ in range(3)]
        for r in responses:
            r.json.side_effect = ValueError("bad json")
        self._mock_session(monkeypatch, responses)

        assert openalex_client._request_json({"search": "q"}) is None

    def test_search_works_returns_empty_when_request_fails(self, monkeypatch):
        monkeypatch.setattr(openalex_client, "_request_json", lambda p: None)
        assert openalex_client.search_works("q", 5) == []

    def test_search_works_returns_empty_when_payload_empty(self, monkeypatch):
        monkeypatch.setattr(openalex_client, "_request_json", lambda p: {})
        assert openalex_client.search_works("q", 5) == []

    def test_search_works_maps_all_fields(self, monkeypatch):
        payload = {
            "results": [{
                "id": "https://openalex.org/W1",
                "doi": "https://doi.org/10.1/x",
                "title": "Sample",
                "publication_year": 2023,
                "authorships": [
                    {"author": {"display_name": "Alice"}},
                    {"author": {"display_name": "Bob"}},
                ],
                "primary_location": {"source": {"display_name": "Nature"}},
                "abstract_inverted_index": {"Hello": [0], "world": [1]},
                "type": "article",
            }]
        }
        monkeypatch.setattr(openalex_client, "_request_json", lambda p: payload)

        paper = openalex_client.search_works("q", 1)[0]

        assert paper == {
            "title": "Sample",
            "authors": "Alice, Bob",
            "year": 2023,
            "venue": "Nature",
            "abstract": "Hello world",
            "doi": "https://doi.org/10.1/x",
            "url": "https://doi.org/10.1/x",
            "openalex_id": "https://openalex.org/W1",
        }

    def test_search_works_defaults_title_to_untitled(self, monkeypatch):
        payload = {"results": [{"id": "x"}]}
        monkeypatch.setattr(openalex_client, "_request_json", lambda p: payload)
        assert openalex_client.search_works("q", 1)[0]["title"] == "Untitled"

    def test_search_works_defaults_authors(self, monkeypatch):
        payload = {"results": [{"id": "x", "title": "T"}]}
        monkeypatch.setattr(openalex_client, "_request_json", lambda p: payload)
        assert (
                openalex_client.search_works("q", 1)[0]["authors"]
                == "Authors not specified"
        )

    def test_search_works_filters_authors_without_display_name(self, monkeypatch):
        payload = {"results": [{
            "id": "x", "title": "T",
            "authorships": [
                {"author": {}},
                {"author": {"display_name": "Alice"}},
                {"author": {"display_name": ""}},
                {"author": {"display_name": "Bob"}},
            ],
        }]}
        monkeypatch.setattr(openalex_client, "_request_json", lambda p: payload)
        assert openalex_client.search_works("q", 1)[0]["authors"] == "Alice, Bob"

    def test_search_works_limits_authors_to_five(self, monkeypatch):
        authorships = [{"author": {"display_name": f"A{i}"}} for i in range(10)]
        payload = {"results": [{"id": "x", "title": "T", "authorships": authorships}]}
        monkeypatch.setattr(openalex_client, "_request_json", lambda p: payload)

        authors = openalex_client.search_works("q", 1)[0]["authors"].split(", ")
        assert authors == ["A0", "A1", "A2", "A3", "A4"]

    def test_search_works_uses_type_when_source_missing(self, monkeypatch):
        payload = {"results": [{"id": "x", "title": "T", "type": "article"}]}
        monkeypatch.setattr(openalex_client, "_request_json", lambda p: payload)
        assert openalex_client.search_works("q", 1)[0]["venue"] == "article"

    def test_search_works_url_falls_back_to_openalex_id(self, monkeypatch):
        payload = {"results": [{"id": "https://openalex.org/W2", "title": "T"}]}
        monkeypatch.setattr(openalex_client, "_request_json", lambda p: payload)

        paper = openalex_client.search_works("q", 1)[0]
        assert paper["doi"] is None
        assert paper["url"] == "https://openalex.org/W2"

    def test_search_works_passes_search_and_per_page(self, monkeypatch):
        captured = {}

        def fake(params):
            captured.update(params)
            return {"results": []}

        monkeypatch.setattr(openalex_client, "_request_json", fake)
        openalex_client.search_works("my query", 50)

        assert captured["search"] == "my query"
        assert captured["per-page"] == 50
        for field in (
                "id", "doi", "title", "publication_year",
                "authorships", "primary_location",
                "abstract_inverted_index", "type",
        ):
            assert field in captured["select"]

    def test_search_works_clamps_limit_to_upper_bound(self, monkeypatch):
        captured = {}
        monkeypatch.setattr(
            openalex_client, "_request_json",
            lambda p: captured.update(p) or {"results": []},
        )
        openalex_client.search_works("q", 500)
        assert captured["per-page"] == 100

    def test_search_works_clamps_limit_to_lower_bound(self, monkeypatch):
        captured = {}
        monkeypatch.setattr(
            openalex_client, "_request_json",
            lambda p: captured.update(p) or {"results": []},
        )
        openalex_client.search_works("q", 0)
        assert captured["per-page"] == 1
