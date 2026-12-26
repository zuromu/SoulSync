"""Phase 13 tests: 'Managed library' onboarding preset."""

from __future__ import annotations

from core.metadata import managed_library_preset as MLP


class _MemoryConfig:
    def __init__(self, initial=None):
        self.data = dict(initial or {})

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value):
        self.data[key] = value


def test_managed_library_preset_apply_exclude_and_individual_toggle():
    cfg = _MemoryConfig()
    before = MLP.describe_managed_library_preset(cfg)
    assert before["fully_applied"] is False
    assert before["already_set_count"] == 0
    assert before["total"] == len(MLP.MANAGED_LIBRARY_PRESET_SETTINGS)

    # Apply preset while excluding ReplayGain (user opt-out during setup).
    res = MLP.apply_managed_library_preset(
        cfg, exclude_keys=["repair.jobs.replaygain_filler.enabled"]
    )
    assert res["success"] is True
    assert "repair.jobs.replaygain_filler.enabled" in res["skipped"]
    assert "repair.jobs.album_tag_consistency.enabled" in res["applied"]
    assert cfg.get("repair.jobs.replaygain_filler.enabled") is None
    assert cfg.get("repair.jobs.album_tag_consistency.enabled") is True
    assert cfg.get("metadata_enhancement.single_to_album") is True
    assert cfg.get("metadata_enhancement.album_art_order") == ["itunes", "deezer", "caa", "audiodb"]
    assert cfg.get("metadata_enhancement.atomic_publish") is True

    # Apply full preset, then toggle one option off independently.
    MLP.apply_managed_library_preset(cfg)
    after = MLP.describe_managed_library_preset(cfg)
    assert after["fully_applied"] is True

    cfg.set("metadata_enhancement.single_to_album", False)
    toggled = MLP.describe_managed_library_preset(cfg)
    assert toggled["fully_applied"] is False
    assert toggled["already_set_count"] == toggled["total"] - 1
    assert cfg.get("repair.jobs.missing_lyrics.enabled") is True


def test_preset_job_toggle_survives_startup_reconcile(monkeypatch):
    """#3035: preset-enabled repair jobs must stay enabled after startup reconcile."""
    from core.automation import migrate_repair_jobs as M
    from core.repair_jobs import get_all_jobs

    jobs = ("album_release_year_repair", "metadata_gap_filler")

    cfg = _MemoryConfig()
    rows = {job: {"id": n, "enabled": 0} for n, job in enumerate(jobs, 1)}

    def fake_find(database, profile_id, job_id, action_type="run_repair_job"):
        row = rows.get(job_id)
        if not row:
            return None
        return {"id": row["id"], "enabled": row["enabled"], "action_type": action_type,
                "action_config": {"job_id": job_id}, "owned_by": "system:repair_job"}

    def fake_set(database, engine, job_id, enabled, action_type="run_repair_job"):
        if job_id in rows:
            rows[job_id]["enabled"] = 1 if enabled else 0
        return True

    monkeypatch.setattr(M, "_find_system_automation", fake_find)
    monkeypatch.setattr(M, "set_system_job_enabled", fake_set)

    MLP.apply_managed_library_preset(
        cfg,
        exclude_keys=["metadata_enhancement.single_to_album",
                      "metadata_enhancement.classical_composer_first_sort"],
        database=object(),
        engine=object(),
    )

    assert rows["album_release_year_repair"]["enabled"] == 1
    assert rows["metadata_gap_filler"]["enabled"] == 1

    all_jobs = get_all_jobs()
    for job in jobs:
        M._reconcile_job_toggle(rows[job], job, all_jobs[job], "repair.jobs", False, cfg, None)

    assert cfg.get("repair.jobs.album_release_year_repair.enabled") is True
    assert cfg.get("repair.jobs.metadata_gap_filler.enabled") is True
