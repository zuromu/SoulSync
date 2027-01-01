from __future__ import annotations

import json

from core.video.importer import _names_other_title


def _dl(ep_title=None):
    ctx = {"title": "Tenchi Muyo! Ryo-Ohki", "season": 5, "episode": 1}
    if ep_title is not None:
        ctx["episode_title"] = ep_title
    return {
        "release_title": "Tenchi.Muyo.Ryo-Ohki.S05E01.1080p.WEB-DL",
        "search_ctx": json.dumps(ctx),
    }


WANT = ["Tenchi Muyo! Ryo-Ohki"]


def test_episode_title_tag_does_not_reject_same_episode():
    dl = _dl("Step Mother, Step Sister, Inheritance, And...")
    cases = [
        "Bell mère, Demi sœur et Héritage… (義母と義姉と遺産と…), S05E01",
        "Step Mother, Step Sister, Inheritance, And... S05E01",
        "S05E01 - Step Mother, Step Sister, Inheritance, And...",
    ]
    # the French/Japanese tag is the same episode title in another language;
    # accept it when that title is known, and also when only the English one is.
    assert _names_other_title(dl, "ep.mkv",
                              {"container_title": cases[1]}, WANT) is None
    assert _names_other_title(dl, "ep.mkv",
                              {"container_title": cases[2]}, WANT) is None
    dl_fr = _dl("Bell mère, Demi sœur et Héritage… (義母と義姉と遺産と…)")
    assert _names_other_title(dl_fr, "ep.mkv",
                              {"container_title": cases[0]}, WANT) is None


def test_episode_title_tag_still_rejects_other_show():
    dl = _dl("Step Mother, Step Sister, Inheritance, And...")
    tag = "The.100.S01E01.1080p.BluRay.x265-RARBG"
    assert _names_other_title(dl, "ep.mkv", {"container_title": tag}, WANT) == "The 100"
