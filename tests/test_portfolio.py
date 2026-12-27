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
    assert len(hits) == 1
    assert hits[0][0].slug == "mario-ops"
