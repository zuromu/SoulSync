from collections import OrderedDict

import core.metadata.source as source


def test_import_artist_lookup_passes_album(monkeypatch):
    monkeypatch.setattr(source, "mb_artist_cache", OrderedDict())
    calls = []

    class Svc:
        def match_artist(self, name, owned_titles=None):
            calls.append((name, owned_titles))
            return {"mbid": "x", "name": name}

    source._resolve_mb_artist_named(
        Svc(), {"artist": "ISAAK", "album": "Always on the run (EP)"}, "ISAAK"
    )

    assert calls == [("ISAAK", ["Always on the run (EP)"])]
