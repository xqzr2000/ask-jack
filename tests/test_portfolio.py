"""Offline tests validating the curated info/ portfolio bundle and asset safety."""

from __future__ import annotations

from pathlib import Path

from ask_jack.portfolio import DEFAULT_INFO_DIR, PortfolioLibrary


def test_mario_ops_brief_and_assets_load_cleanly():
    lib = PortfolioLibrary(DEFAULT_INFO_DIR)
    assert "mario-ops" in lib.projects

    mario = lib.get("mario-ops")
    assert mario is not None
    assert mario.title == "Mario Ops"
    assert mario.status == "complete"
    assert len(mario.assets) == 6
    assert len(mario.starter_questions) >= 2

    for asset in mario.assets:
        assert asset.local_path.is_file()
        assert asset.url == f"/assets/mario-ops/{asset.file}"
        assert lib.resolve_asset("mario-ops", asset.file) == asset.local_path


def test_path_traversal_is_blocked():
    lib = PortfolioLibrary(DEFAULT_INFO_DIR)
    assert lib.get("../etc/passwd") is None
    assert lib.get("mario-ops/../../README.md") is None
    assert lib.resolve_asset("mario-ops", "../brief.md") is None
    assert lib.resolve_asset("mario-ops", "../../pyproject.toml") is None


def test_info_briefs_contain_no_em_dashes():
    for brief_path in Path(DEFAULT_INFO_DIR).glob("*/brief.md"):
        text = brief_path.read_text(encoding="utf-8")
        assert "\u2014" not in text, f"Found em-dash in {brief_path}"


def test_portfolio_search_finds_mario_results():
    lib = PortfolioLibrary(DEFAULT_INFO_DIR)
    hits = lib.search("Double DQN Astra 5 of 9")
    assert len(hits) >= 1
    assert hits[0][0].slug == "mario-ops"


def test_cs336_brief_assets_and_project_matching():
    lib = PortfolioLibrary(DEFAULT_INFO_DIR)
    assert {"cs336", "mario-ops"}.issubset(lib.projects.keys())

    cs336 = lib.get("cs336")
    assert cs336 is not None
    assert cs336.title == "Stanford CS336 Llama Adaptation"
    assert cs336.status == "complete"
    assert len(cs336.assets) == 5
    assert len(cs336.starter_questions) == 4

    for asset in cs336.assets:
        assert asset.local_path.is_file()
        assert asset.url == f"/assets/cs336/{asset.file}"
        assert lib.resolve_asset("cs336", asset.file) == asset.local_path

    assert [p.slug for p in lib.match_projects_in_text("Walk me through CS336: how did the 3 tracks scale from 22.7M to 1.38B?")] == ["cs336"]
    assert [p.slug for p in lib.match_projects_in_text("How did the 1.38B Track 3 model reach GPT-2 XL's CORE score for $156?")] == ["cs336"]
    assert [p.slug for p in lib.match_projects_in_text("Did the in-game notes actually help Astra reach the flag?")] == ["mario-ops"]

    hits = lib.search("CORE 0.2584 ClimbMix Modal 8xH100")
    assert len(hits) >= 1
    assert hits[0][0].slug == "cs336"
