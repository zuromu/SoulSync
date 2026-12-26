"""#3039: a radio edit that is the same cut as the expected original.

the source title has no version tag, the fingerprint matches a recording
labelled "(Radio Edit)" that runs the same length as the file and the
source. that label names this cut, not a different version delivered, so
the version gate must not fail it.
"""

import pytest

import core.matching.audio_verification as av
from core.matching.audio_verification import Decision, evaluate


class _FakeEngine:
    def detect_version_type(self, filename):
        f = (filename or '').lower()
        if 'radio edit' in f or 'radio version' in f or 'clean edit' in f:
            return 'radio', 0.08
        if 'remix' in f or 'rmx' in f or 'rework' in f or ('edit' in f and 'edition' not in f):
            return 'remix', 0.15
        if 'live' in f:
            return 'live', 0.20
        if 'instrumental' in f or 'karaoke' in f:
            return 'instrumental', 0.25
        if 'acoustic' in f:
            return 'acoustic', 0.12
        return 'original', 0.0


@pytest.fixture(autouse=True)
def _fake_version_engine(monkeypatch):
    monkeypatch.setattr(av, '_match_engine', _FakeEngine())


def _rec(title, artist, duration=None, score=0.99, mbid=None):
    return {
        'mbid': mbid or f'{title}-{artist}-{duration}',
        'title': title,
        'artist': artist,
        'score': score,
        'duration': duration,
    }


def test_radio_edit_same_length_as_source_is_not_a_version_mismatch():
    """the reported case: source/file 224.8s, radio edit recording 225s."""
    recs = [_rec("I'll See You Again (Radio Edit)", 'S3RL feat Chi Chi', duration=225)]
    out = evaluate(
        "I'll See You Again (feat. Chi Chi)", 'S3RL', recs,
        fingerprint_score=0.99, file_duration_s=224.8, expected_duration_s=224.8,
    )
    assert out.decision != Decision.FAIL, out.reason


def test_radio_edit_same_length_without_source_length_is_not_a_version_mismatch():
    """the library scan has no source length; file and recording still agree."""
    recs = [_rec("I'll See You Again (Radio Edit)", 'S3RL feat Chi Chi', duration=225)]
    out = evaluate(
        "I'll See You Again (feat. Chi Chi)", 'S3RL', recs,
        fingerprint_score=0.99, file_duration_s=224.8,
    )
    assert out.decision != Decision.FAIL, out.reason


def test_radio_edit_different_length_still_fails():
    """a real radio edit cut (shorter) delivered for the original is still wrong."""
    recs = [_rec("I'll See You Again (Radio Edit)", 'S3RL feat Chi Chi', duration=180)]
    out = evaluate(
        "I'll See You Again (feat. Chi Chi)", 'S3RL', recs,
        fingerprint_score=0.99, file_duration_s=224.8, expected_duration_s=224.8,
    )
    assert out.decision == Decision.FAIL, out.reason


def test_remix_same_length_still_fails_without_source_length():
    """same-length evidence is only trusted for a radio edit label."""
    recs = [_rec("I'll See You Again (Remix)", 'S3RL feat Chi Chi', duration=225)]
    out = evaluate(
        "I'll See You Again (feat. Chi Chi)", 'S3RL', recs,
        fingerprint_score=0.99, file_duration_s=224.8,
    )
    assert out.decision == Decision.FAIL, out.reason
