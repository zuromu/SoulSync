"""#2866: an unowned artist's radio, the place of a top song, and a playlist
song's link to the catalogue album it already knows.

All three go through the same catalogue rows: radio accepts the ``xar-`` /
``xal-`` ids the artist and album pages use, the album page heals the
track/disc number a top song could not know, and a playlist entry links the
album a search already linked its row to.
"""

from __future__ import annotations

import pytest

from core.subsonic import catalogue as C
from core.subsonic import on_the_fly as OTF
from database.music_database import MusicDatabase
from tests.subsonic.test_on_the_fly_2422_2425 import _make_app, _make_auth

VESSELS = [("Satellite", 2), ("Monster", 13), ("The Order", 1)]


class FakeDeezer:
    def search_artists(self, q, limit=20):
        return [{"id": 18, "name": "STARSET"}]

    def search_albums(self, q, limit=20):
        return [{"id": 32, "title": "Vessels", "artist": {"id": 18, "name": "STARSET"},
                 "release_date": "2017-01-20", "record_type": "album", "nb_tracks": 15}]

    def get_artist_albums_list(self, artist_id, album_type="album,single"):
        return [{"id": 32, "title": "Vessels", "record_type": "album", "release_date": "2017-01-20",
                 "artist": {"id": 18, "name": "STARSET"}, "nb_tracks": 15}]

    def get_album_tracks_raw(self, album_id):
        return [{"id": 100 + n, "title": t, "artist": {"name": "STARSET"},
                 "track_position": n, "disk_number": 1, "duration": 250} for t, n in VESSELS]

    def get_artist_top_tracks(self, artist_id, limit=10):
        # the real client's shape: no release date and no track position
        return [{"id": str(100 + n), "name": t, "artists": [{"id": "18", "name": "STARSET"}],
                 "album": {"id": "32", "name": "Vessels", "album_type": "album", "release_date": "",
                           "images": [], "total_tracks": 0, "artists": [{"name": "STARSET"}]},
                 "duration_ms": 250000, "track_number": None, "disc_number": 1}
                for t, n in VESSELS if t != "The Order"]


@pytest.fixture(autouse=True)
def fake(monkeypatch):
    monkeypatch.setattr(C, "_client_factory", FakeDeezer)
    C._search_cache.clear()
    yield
    C._search_cache.clear()


ON = {"music_apps.on_the_fly_enabled": True, C.SWITCH: True}


def _setup(tmp_path, cfg=ON):
    mdb = MusicDatabase(str(tmp_path / "m.db"))
    pid, auth = _make_auth(mdb)
    app = _make_app(mdb, cfg)
    client = app.test_client()

    def call(method, data):
        return client.post("/rest/" + method, data={**auth, **data}).get_json()["subsonic-response"]
    return mdb, pid, call


def _catalogue(mdb):
    art = C.artist_for_provider_id(mdb, 18, "STARSET")
    alb = C.album_row_for(mdb, 32, name="Vessels", artist_name="STARSET",
                          artist_provider_id=18, release_date="2017-01-20")
    return art, alb


def test_artist_and_album_radio_play_for_unowned_catalogue(tmp_path):
    mdb, _pid, call = _setup(tmp_path)
    art, alb = _catalogue(mdb)

    r = call("getSimilarSongs2", {"id": "xar-%d" % art["id"]})
    assert r["status"] == "ok"
    assert [s["title"] for s in r["similarSongs2"]["song"]] == ["Satellite", "Monster"]

    r = call("getSimilarSongs2", {"id": "xal-%d" % alb["id"]})
    assert r["status"] == "ok"
    assert [s["title"] for s in r["similarSongs2"]["song"]] == ["Satellite", "Monster"]


def test_radio_for_unowned_catalogue_without_on_the_fly_is_refused(tmp_path):
    mdb, _pid, call = _setup(tmp_path, {C.SWITCH: True})
    art, _alb = _catalogue(mdb)
    r = call("getSimilarSongs2", {"id": "xar-%d" % art["id"]})
    # the catalogue is only visible with on-the-fly: the id is unknown then
    assert r["status"] == "failed" and r["error"]["code"] == 70


def test_top_song_place_heals_on_the_album_page(tmp_path):
    mdb, _pid, call = _setup(tmp_path)
    art, alb = _catalogue(mdb)

    first = call("getTopSongs", {"id": "xar-%d" % art["id"], "count": 50})["topSongs"]["song"]
    assert [s["title"] for s in first] == ["Satellite", "Monster"]
    # deezer's top songs carry no place; the album's date is known
    assert all(s.get("track") is None for s in first)
    assert [s.get("year") for s in first] == [2017, 2017]

    album = call("getAlbum", {"id": "xal-%d" % alb["id"]})["album"]
    assert [(s["title"], s.get("track")) for s in album["song"]] == [
        ("Satellite", 2), ("Monster", 13), ("The Order", 1)]

    # the rows the top songs made are the album's rows: the place is kept
    again = {s["title"]: s for s in call("getTopSongs", {"id": "xar-%d" % art["id"], "count": 50})["topSongs"]["song"]}
    assert again["Satellite"]["track"] == 2 and again["Satellite"]["discNumber"] == 1
    assert again["Monster"]["track"] == 13 and again["Monster"]["discNumber"] == 1


def test_playlist_song_links_the_catalogue_album_it_already_knows(tmp_path):
    mdb, pid, call = _setup(tmp_path)
    _art, alb = _catalogue(mdb)
    pl = mdb.mirror_playlist(
        source="listenbrainz", source_playlist_id="lb-weekly", name="ListenBrainz Weekly",
        tracks=[{"track_name": "Monster", "artist_name": "STARSET", "album_name": "Vessels",
                 "duration_ms": 250000}], profile_id=pid)

    entry = call("getPlaylist", {"id": "pl-%d" % pl})["playlist"]["entry"][0]
    assert entry.get("albumId") is None and entry.get("artistId") is None

    # a search of the same song links its row (the state the issue found)
    OTF.link_ext_album(mdb, int(entry["id"].split("-")[1]), int(alb["id"]))

    entry = call("getPlaylist", {"id": "pl-%d" % pl})["playlist"]["entry"][0]
    assert entry["albumId"] == "xal-%d" % alb["id"]
    assert entry["artistId"] == "xar-%d" % C.find(mdb, "artist", 18)["id"]
