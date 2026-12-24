"""A re-tag finding that writes style, mood or copyright.

The verifier confirms rows without a core check by reading the tag snapshot.
The snapshot has to carry these fields, the same way it carries isrc, bpm and
source ids.
"""

import json

from core.library2.validation import finding_verified

ALL_GOOD = {'title': 'correct', 'artist': 'correct', 'album': 'correct', 'cover': 'not_required'}


def _verify(diff, tags, checks=None):
    snapshot = dict(tags)
    snapshot['_validation'] = {'checks': checks or ALL_GOOD}
    finding = {'finding_type': 'library_retag',
               'details': {'diff': diff, 'validation': {'checks': checks or ALL_GOOD}}}
    return finding_verified(None, finding, [{'tags_json': json.dumps(snapshot)}])


def _row(key, wanted):
    return {'field': key, 'file_key': key, 'file_value': '', 'db_value': wanted, 'changed': True}


def test_style_mood_copyright_in_snapshot_close_the_finding():
    from core.library2.tag_cache import normalized_tag_snapshot

    read = {
        'title': 'The Descent',
        'style': 'Progressive Metal',
        'mood': 'Dark',
        'copyright': '2024 Label',
    }
    snap = normalized_tag_snapshot(read)
    assert snap['style'] == 'Progressive Metal'
    assert snap['mood'] == 'Dark'
    assert snap['copyright'] == '2024 Label'

    diff = [_row('style', 'Progressive Metal'), _row('mood', 'Dark'), _row('copyright', '2024 Label')]
    assert _verify(diff, snap) is not False


def test_missing_style_mood_copyright_stay_open():
    diff = [_row('style', 'Progressive Metal'), _row('mood', 'Dark'), _row('copyright', '2024 Label')]
    assert _verify(diff, {}) is False


def test_a_file_without_them_gets_no_empty_keys():
    from core.library2.tag_cache import normalized_tag_snapshot

    snap = normalized_tag_snapshot({'title': 'x', 'style': '', 'mood': None, 'copyright': ''})
    assert 'style' not in snap and 'mood' not in snap and 'copyright' not in snap
