"""a dashed title word is an exclusion word on Soulseek (#2885).

slskd reads a word that starts with "-" as a word to EXCLUDE, and the queries
kept a title's dashed subtitle ("-MIKU EXPO 2014 ...") as it is, so the
original-script queries left out the very word they were looking for.
"""

from types import SimpleNamespace

from core.downloads.search_queries import automatic_search_queries
from core.matching_engine import MusicMatchingEngine


def _track(name, artist="ryo (supercell)", album="HATSUNE MIKU EXPO 2014 IN INDONESIA (Live)"):
    return SimpleNamespace(id="t1", name=name, artists=[artist], album=album, duration_ms=284_000,
                           track_number=1, disc_number=1, popularity=0, isrc=None)


def _exclusion_words(queries):
    return [w for q in queries for w in q.split() if w.startswith('-') and len(w) > 1]


def test_no_query_excludes_a_word_of_the_title():
    queries = automatic_search_queries(MusicMatchingEngine(), _track("メルト -MIKU EXPO 2014 in INDONESIA Live-"))

    assert _exclusion_words(queries) == []
    # the subtitle is searched for, not excluded, and the closing dash stays
    assert any('MIKU EXPO' in q for q in queries)
    assert any(q.endswith('Live-') for q in queries)


def test_a_dash_inside_or_between_words_stays():
    # a separator ("Song - Live") and a compound ("Spider-Man") are not exclusions
    separated = automatic_search_queries(MusicMatchingEngine(), _track("Song - Live", artist="Someone", album=None))
    compound = automatic_search_queries(MusicMatchingEngine(), _track("Spider-Man", artist="Someone", album=None))

    assert any(' - ' in q for q in separated)
    assert _exclusion_words(separated) == []
    assert any('Spider-Man' in q for q in compound)
    assert _exclusion_words(compound) == []
