"""#2867: search pages past the first carry on for unowned songs, albums and
artists, and the source is asked for as many as the page needs."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from core.subsonic import catalogue as C
from core.subsonic import on_the_fly as OTF
from database.music_database import MusicDatabase
from tests.subsonic.conftest import Seed
from tests.subsonic.test_on_the_fly_2422_2425 import _make_app, _make_auth

# the provider's ranking, a duplicate included: one song listed twice (a single
# and its album track), so the page comes back one short if it is cut first
RANKED = (["Magia", "Magia", "Connect", "Mata Ashita", "Sagitta luminis", "魔法少女A"]
          + ["Other %d" % i for i in range(25)])


class FakePrimary:
    asked: list = []

    def search_tracks(self, query, limit=10, **kw):
        self.asked.append(limit)
        return [SimpleNamespace(id="sp%d" % i, name=t, artists=["Kalafina"], album=t, album_id=None,
                                duration_ms=200000, image_url=None, release_date="2022",
                                external_urls={}, explicit=False)
                for i, t in enumerate(RANKED[:limit])]


class FakeDeezer:
    def search_artists(self, q, limit=20):
        return [{"id": 1000 + i, "name": "Artist %02d" % i} for i in range(30)]

    def search_albums(self, q, limit=20):
        return [{"id": 2000 + i, "title": "Album %02d" % i,
                 "artist": {"id": 1, "name": "Some Artist"}} for i in range(30)]


@pytest.fixture(autouse=True)
def fakes(monkeypatch):
    import core.metadata.registry as R
    primary = FakePrimary()
    primary.asked.clear()
    monkeypatch.setattr(R, "get_primary_source", lambda: "spotify")
    monkeypatch.setattr(R, "get_client_for_source", lambda src: primary)
    monkeypatch.setattr(C, "_client_factory", FakeDeezer)
    C._search_cache.clear()
    yield primary
    C._search_cache.clear()


ON = {"music_apps.on_the_fly_enabled": True, C.SWITCH: True}
_auths = {}


def _lib(tmp_path):
    mdb = MusicDatabase(str(tmp_path / "m.db"))
    s = Seed(mdb)
    a = s.artist("Known Artist")
    al = s.album(a, "Owned Album", year=2020)
    s.track(al, "Owned Song", n=1, duration=200000, path="/music/owned.flac")
    return mdb


def _get(mdb, method, data):
    if str(mdb.database_path) not in _auths:
        _auths[str(mdb.database_path)] = _make_auth(mdb)[1]
    app = _make_app(mdb, ON, ext_search=lambda q, n: OTF.default_otf_search(q, n, timeout_s=10))
    with app.test_client() as c:
        return c.post(f"/rest/{method}", data={**_auths[str(mdb.database_path)], **data}).get_json()["subsonic-response"]


def _titles(res, kind):
    return [x.get("title") or x.get("name") for x in res["searchResult3"].get(kind, [])]


def test_a_second_page_of_unowned_songs(tmp_path):
    mdb = _lib(tmp_path)
    base = {"query": "glichery", "artistCount": 0, "albumCount": 0, "songCount": 4}
    first = _get(mdb, "search3", {**base, "songOffset": 0})
    second = _get(mdb, "search3", {**base, "songOffset": 4})
    assert _titles(first, "song") == ["Magia", "Connect", "Mata Ashita", "Sagitta luminis"]
    assert _titles(second, "song") == ["魔法少女A", "Other 0", "Other 1", "Other 2"]


def test_a_second_page_of_unowned_albums_and_artists(tmp_path):
    mdb = _lib(tmp_path)
    albums = _get(mdb, "search3", {"query": "daft punk", "artistCount": 0, "songCount": 0,
                                  "albumCount": 4, "albumOffset": 4})
    artists = _get(mdb, "search3", {"query": "daft punk", "albumCount": 0, "songCount": 0,
                                   "artistCount": 4, "artistOffset": 4})
    assert _titles(albums, "album") == ["Album 04", "Album 05", "Album 06", "Album 07"]
    assert _titles(artists, "artist") == ["Artist 04", "Artist 05", "Artist 06", "Artist 07"]


def test_a_full_page_asks_the_source_for_all_of_it(tmp_path, fakes):
    mdb = _lib(tmp_path)
    res = _get(mdb, "search3", {"query": "glichery", "artistCount": 0, "albumCount": 0, "songCount": 50})
    assert len(_titles(res, "song")) == 30
    assert fakes.asked == [50]
