"""#2952: Deezer's album tracklist carries an ISRC per track, and
``get_album_tracks`` dropped it while building its Spotify-shaped items, so the
completeness path never filled a track's empty ISRC from a Deezer tracklist."""

from __future__ import annotations

from core import deezer_client as DC
from core.library2.provider_adapters import _normalize_tracklist

TRACKS = {"data": [{
    "id": 4059696291, "title": "還有明天", "isrc": "TWU712614528",
    "duration": 127, "track_position": 4, "disk_number": 1,
    "explicit_lyrics": False,
    "artist": {"id": 102456832, "name": "塞壬唱片-MSR"},
    "link": "https://www.deezer.com/track/4059696291",
}]}
ALBUM = {"id": 996740681, "title": "人們, 我們 (Original Soundtrack)",
         "release_date": "2026-04-09"}


class _NoCache:
    def get_entity(self, *a, **k):
        return None

    def store_entity(self, *a, **k):
        pass


def _client(monkeypatch):
    monkeypatch.setattr(DC, "get_metadata_cache", lambda: _NoCache())
    client = object.__new__(DC.DeezerClient)
    monkeypatch.setattr(
        client, "_api_get",
        lambda path, params=None: TRACKS if path.endswith("/tracks") else ALBUM,
        raising=False)
    return client


def test_album_tracks_keep_the_isrc(monkeypatch):
    result = _client(monkeypatch).get_album_tracks("996740681")

    assert result["items"][0]["isrc"] == "TWU712614528"


def test_the_tracklist_entry_carries_the_isrc(monkeypatch):
    """What completeness reads: TracklistTrack.from_item takes ``isrc`` from
    the item, so the normalized entry only has it when the client keeps it."""
    result = _client(monkeypatch).get_album_tracks("996740681")

    assert _normalize_tracklist(result, "deezer")[0].isrc == "TWU712614528"
