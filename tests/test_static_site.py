"""Tests for the static GitHub Pages bundle builder and curated card grounding."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from ask_jack.agent import find_ungrounded_claims
from ask_jack.cache import normalize_question
from ask_jack.portfolio import DEFAULT_INFO_DIR, PortfolioLibrary
from ask_jack.static_cards import build_static_bundle_data

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from build_static_site import build_static_site


def test_every_starter_question_has_grounded_static_card():
    lib = PortfolioLibrary(DEFAULT_INFO_DIR)
    bundle = build_static_bundle_data(lib)
    cards = bundle["cards"]

    for brief in lib.projects.values():
        source_text, _ = lib.format_brief_for_llm(brief)
        for q in brief.starter_questions:
            key = normalize_question(q)
            assert key in cards, f"Missing static card for starter question: {q!r}"
            card = cards[key]
            assert card["project_slug"] == brief.slug
            assert card["repo_url"] == brief.repo_url
            assert len(card["metrics"]) <= 3
            assert 2 <= len(card["bullets"]) <= 3

            # Verify every percentage and filename stated in the static card appears in brief.md
            metric_text = " ".join(f"{m['label']} {m['value']}" for m in card["metrics"])
            combined = "\n".join([card["headline"], metric_text, *card["bullets"], card["details"]])
            ungrounded = find_ungrounded_claims(combined, source_text)
            assert ungrounded == [], f"Ungrounded claims in static card {q!r}: {ungrounded}"


def test_track3_card_shows_track3_visuals():
    bundle = build_static_bundle_data(PortfolioLibrary(DEFAULT_INFO_DIR))
    question = "How did the 1.38B Track 3 model reach GPT-2 XL's CORE score for $156?"
    card = bundle["cards"][normalize_question(question)]
    assert [a["file"] for a in card["spotlight_assets"]] == ["track3_core.png", "track3_cost.png"]

    # The home page pairs starter question N with asset N for its thumbnail.
    cs336 = next(p for p in bundle["projects"] if p["slug"] == "cs336")
    assert cs336["assets"][cs336["starter_questions"].index(question)]["file"] == "track3_core.png"


def test_build_static_site_emits_self_contained_bundle(tmp_path: Path):
    out = tmp_path / "_site"
    stats = build_static_site(out)
    assert stats["projects"] == 3
    assert stats["cards"] == 10
    assert stats["assets"] == 18  # 4 BaseAgent + 6 Mario Ops + 8 CS336

    html = (out / "index.html").read_text(encoding="utf-8")
    assert 'data-ask-jack-mode="static"' in html
    assert "/static/" not in html
    assert 'href="./styles.css"' in html
    assert 'src="./app.js"' in html
    assert (out / ".nojekyll").is_file()
    assert (out / "jack-icon.png").is_file()
    assert (out / "jack-full.png").is_file()

    raw_json = (out / "static-data.json").read_text(encoding="utf-8")
    assert "\u2014" not in raw_json
    data = json.loads(raw_json)

    # Every relative asset URL in static-data.json resolves to a real copied file
    for proj in data["projects"]:
        if proj.get("hero_asset"):
            rel = proj["hero_asset"]["url"].lstrip("./")
            assert (out / rel).is_file(), f"Missing hero asset {rel}"
        for asset in proj.get("assets", []):
            rel = asset["url"].lstrip("./")
            assert (out / rel).is_file(), f"Missing project asset {rel}"

    for card in data["cards"].values():
        for asset in [*card.get("spotlight_assets", []), *card.get("all_assets", [])]:
            rel = asset["url"].lstrip("./")
            assert (out / rel).is_file(), f"Missing card asset {rel}"
