"""#2868: a search in another spelling of an artist (the library's name is the
primary source's, deezer spells it differently) found deezer's hit, but the
hit was dropped because the library owns that name, so nothing was left.
the library's own entry now stands in for it."""

from __future__ import annotations

import pytest

from core.subsonic import catalogue as C
from database.music_database import MusicDatabase
from tests.subsonic.conftest import Seed
from tests.subsonic.test_on_the_fly_2422_2425 import _make_app, _make_auth


class FakeDeezer:
    def search_artists(self, q, limit=20):
        # deezer has the artist under its romanised spelling only
        return [{"id": 145997502, "name": "Saishinonana", "picture_xl": None}]

    def search_albums(self, q, limit=20):
        return [{"id": 3785, "title": "Drunker Tranquilizer",
                 "artist": {"id": 145997502, "name": "Saishinonana"},
                 "record_type": "single", "release_date": "2022-09-10", "nb_tracks": 1}]


@pytest.fixture(autouse=True)
def fake(monkeypatch):
    monkeypatch.setattr(C, "_client_factory", FakeDeezer)
    C._search_cache.clear()
    yield
    C._search_cache.clear()


ON = {"music_apps.on_the_fly_enabled": True, C.SWITCH: True}
_auths = {}


def _lib(tmp_path):
    mdb = MusicDatabase(str(tmp_path / "m.db"))
    s = Seed(mdb)
    a = s.artist("Saishinonana")
    al = s.album(a, "Drunker Tranquilizer", year=2022)
    s.track(al, "Drunker Tranquilizer", n=1, duration=196000, path="/music/saishinonana/01.opus")
    return mdb


def _search3(mdb, query):
    if str(mdb.database_path) not in _auths:
        _auths[str(mdb.database_path)] = _make_auth(mdb)[1]
    app = _make_app(mdb, ON)
    with app.test_client() as c:
        r = c.post("/rest/search3", data={**_auths[str(mdb.database_path)], "query": query})
    return r.get_json()["subsonic-response"]["searchResult3"]


def test_a_search_in_another_spelling_still_lists_the_library_artist_and_album(tmp_path):
    mdb = _lib(tmp_path)
    r = _search3(mdb, "彩糸乃七")
    assert [x["name"] for x in r.get("artist", [])] == ["Saishinonana"]
    assert [x["name"] for x in r.get("album", [])] == ["Drunker Tranquilizer"]


def test_the_library_entry_is_listed_once_when_its_own_search_finds_it(tmp_path):
    mdb = _lib(tmp_path)
    r = _search3(mdb, "Saishinonana")
    assert [x["name"] for x in r.get("artist", [])] == ["Saishinonana"]
    assert [x["name"] for x in r.get("album", [])] == ["Drunker Tranquilizer"]
