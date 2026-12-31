"""#3185: a manual-match search that couldn't run read as "No results".

Discogs answers 401 without a token (and for a refused one); Last.fm
answers nothing without an API key or with one it has turned away. Both
reached the match window as an empty list, so a service that was never
searched looked like an artist that wasn't there. The search layer now
says what stopped it, and a genuine miss stays a genuine miss.
"""

from __future__ import annotations

import time
from types import SimpleNamespace

import pytest

import core.discogs_client as discogs_module
import core.lastfm_client as lastfm_module
import core.library.service_search as ss
from core.discogs_client import DiscogsClient
from core.lastfm_client import LastFMClient, note_key_rejected, reset_key_state


class _NoSearchCache:
    """The provider cache stands aside: the API answer is what's under test."""

    def get_search_results(self, *args, **kwargs):
        return None

    def store_entities_bulk(self, *args, **kwargs):
        pass

    def store_search_results(self, *args, **kwargs):
        pass


class _Response:
    def __init__(self, status_code, body=None):
        self.status_code = status_code
        self._body = body if body is not None else {}

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class _ScriptedSession:
    """answers scripted responses in order, like the provider would."""

    def __init__(self, responses):
        self._responses = list(responses)

    def get(self, *args, **kwargs):
        return self._responses.pop(0)


@pytest.fixture(autouse=True)
def _fast_and_clean(monkeypatch):
    monkeypatch.setattr(discogs_module, 'MIN_API_INTERVAL', 0)
    monkeypatch.setattr(discogs_module, 'MIN_API_INTERVAL_AUTH', 0)
    monkeypatch.setattr(discogs_module, '_last_api_call_time', time.time())
    monkeypatch.setattr(lastfm_module, 'MIN_API_INTERVAL', 0)
    monkeypatch.setattr(lastfm_module, '_last_api_call_time', time.time())
    reset_key_state()
    yield
    reset_key_state()


# ── the Discogs client tells the truth about a token ─────────────────────────


def test_discogs_without_a_token_admits_it_is_not_configured():
    client = DiscogsClient()

    assert not client.is_authenticated()
    # the old answer was True "Works without auth" — but the API greets a
    # tokenless request with 401 "You must authenticate to access this
    # resource", so a search can only ever come back empty
    assert not client.is_configured()


def test_a_discogs_refusal_is_remembered_not_swallowed():
    client = DiscogsClient(token='token-3185')
    client.session = _ScriptedSession([
        _Response(401, {'message': 'You must authenticate to access this resource.'}),
        _Response(200, {'results': []}),
    ])

    assert client._api_get('/database/search') is None
    assert client.last_api_error == 401
    assert client._api_get('/database/search') == {'results': []}
    assert client.last_api_error is None


# ── the manual-match search says why it didn't run ───────────────────────────


def test_discogs_without_a_token_is_an_error_not_no_results(monkeypatch):
    monkeypatch.setattr(discogs_module, 'get_metadata_cache', lambda: _NoSearchCache())
    monkeypatch.setattr(ss, 'discogs_worker', SimpleNamespace(client=DiscogsClient()))

    with pytest.raises(ValueError, match="isn't set up"):
        ss._search_service('discogs', 'artist', 'I Marc 4')


def test_a_refused_discogs_token_is_an_error_not_no_results(monkeypatch):
    monkeypatch.setattr(discogs_module, 'get_metadata_cache', lambda: _NoSearchCache())
    client = DiscogsClient(token='refused-token-3185')
    client.session = _ScriptedSession([
        _Response(401, {'message': 'You must authenticate to access this resource.'}),
    ])
    monkeypatch.setattr(ss, 'discogs_worker', SimpleNamespace(client=client))

    with pytest.raises(ValueError, match='refused the configured token'):
        ss._search_service('discogs', 'artist', 'I Marc 4')


def test_a_discogs_search_that_ran_and_found_nothing_is_still_no_results(monkeypatch):
    monkeypatch.setattr(discogs_module, 'get_metadata_cache', lambda: _NoSearchCache())
    client = DiscogsClient(token='token-3185')
    client.session = _ScriptedSession([_Response(200, {'results': []})])
    monkeypatch.setattr(ss, 'discogs_worker', SimpleNamespace(client=client))

    assert ss._search_service('discogs', 'artist', 'I Marc 4') == []


def test_lastfm_without_a_key_is_an_error_not_no_results(monkeypatch):
    monkeypatch.setattr(ss, 'lastfm_worker', SimpleNamespace(client=LastFMClient()))

    with pytest.raises(ValueError, match="isn't set up"):
        ss._search_service('lastfm', 'artist', 'I Marc 4')


def test_a_refused_lastfm_key_is_an_error_not_no_results(monkeypatch):
    client = LastFMClient(api_key='key-3185')
    note_key_rejected('key-3185', code=26)
    monkeypatch.setattr(ss, 'lastfm_worker', SimpleNamespace(client=client))

    with pytest.raises(ValueError, match='refused the configured API key'):
        ss._search_service('lastfm', 'artist', 'I Marc 4')


def test_a_lastfm_search_that_ran_and_found_nothing_is_still_no_results(monkeypatch):
    client = LastFMClient(api_key='accepted-key-3185')
    client.session = _ScriptedSession([
        _Response(200, {'error': 6, 'message': 'The artist you supplied could not be found'}),
    ])
    monkeypatch.setattr(ss, 'lastfm_worker', SimpleNamespace(client=client))

    assert ss._search_service('lastfm', 'artist', 'Nobody') == []
