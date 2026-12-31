"""A Discogs token saved in Settings > Connections is used at once (#3186).

The Discogs worker builds its client at startup, and the settings save rebuilt
the Last.fm and Genius clients but never Discogs', so a token added after the
server started was only used for matching after a restart. The same save now
rebuilds the Discogs client too, like its two neighbours.

Heavy (imports web_server once), so it lives in its own module like the other
route tests.
"""

from __future__ import annotations

import os
import tempfile

import pytest

# Redirect the DB before importing web_server so it never touches a real library.
_TMP = tempfile.mkdtemp(prefix='soulsync-testdb-discogs-token-')
os.environ['DATABASE_PATH'] = os.path.join(_TMP, 'discogs_token.db')
os.environ['SOULSYNC_TEST_DB_READY'] = '1'

web_server = pytest.importorskip('web_server')


@pytest.fixture
def client():
    return web_server.app.test_client()


def test_saved_discogs_token_reaches_the_running_worker(client, monkeypatch):
    from core.settings import config_manager
    from core.discogs_worker import DiscogsWorker

    # the worker as it runs in the app: a client built while the token in
    # config was still the one before the save
    worker = DiscogsWorker(database=None)
    monkeypatch.setattr(web_server, 'discogs_worker', worker)
    assert worker.client.token != 'fresh-token-3186'

    resp = client.post('/api/settings', json={'discogs': {'token': 'fresh-token-3186'}})

    assert resp.status_code == 200 and resp.get_json()['success']
    # the save wrote the token...
    assert config_manager.get('discogs.token') == 'fresh-token-3186'
    # ...and the running worker searches with it, without a restart
    assert worker.client.token == 'fresh-token-3186'
    assert worker.client.is_authenticated()
    # don't leave the token where a later test in the same process reads it
    config_manager.config_data.get('discogs', {}).pop('token', None)
