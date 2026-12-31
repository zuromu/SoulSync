"""#3185 at the route: the match window's own endpoint answered success
with an empty list when the provider couldn't be searched at all, which
the window rendered as "No results — try a different search." Real app,
real HTTP — the same style as test_credentials_endpoints.py (heavy:
imports web_server once, isolated in its own module)."""

from __future__ import annotations

import os
import tempfile
from types import SimpleNamespace

import pytest

# Redirect the DB before importing web_server so it never touches a real library.
_TMP = tempfile.mkdtemp(prefix='soulsync-testdb-3185-')
os.environ['DATABASE_PATH'] = os.path.join(_TMP, 'search_service.db')
os.environ['SOULSYNC_TEST_DB_READY'] = '1'

web_server = pytest.importorskip('web_server')


@pytest.fixture
def client():
    return web_server.app.test_client()


def test_discogs_without_a_token_is_reported_not_passed_as_empty(client, monkeypatch):
    import core.library.service_search as ss
    from core.discogs_client import DiscogsClient

    unconfigured = DiscogsClient()
    assert not unconfigured.is_authenticated()
    monkeypatch.setattr(ss, 'discogs_worker', SimpleNamespace(client=unconfigured))

    r = client.post('/api/library/search-service', json={
        'service': 'discogs', 'entity_type': 'artist', 'query': 'I Marc 4'})

    body = r.get_json()
    assert body['success'] is False
    assert "isn't set up" in body['error']


def test_lastfm_without_a_key_is_reported_not_passed_as_empty(client, monkeypatch):
    import core.library.service_search as ss
    from core.lastfm_client import LastFMClient

    monkeypatch.setattr(ss, 'lastfm_worker', SimpleNamespace(client=LastFMClient()))

    r = client.post('/api/library/search-service', json={
        'service': 'lastfm', 'entity_type': 'artist', 'query': 'I Marc 4'})

    body = r.get_json()
    assert body['success'] is False
    assert "isn't set up" in body['error']
