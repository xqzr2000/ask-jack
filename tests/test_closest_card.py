"""Tests for web/match.js, which finds the closest ready-made card for a typed question."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from ask_jack.cache import normalize_question
from ask_jack.portfolio import DEFAULT_INFO_DIR, PortfolioLibrary
from ask_jack.static_cards import CARD_WORDS, PROJECT_WORDS, build_static_bundle_data

MATCH_JS = Path(__file__).resolve().parents[1] / "web" / "match.js"
QUESTIONS = list(CARD_WORDS)
BETTER, IMPROVE, FINDING, NOTES, DQN, AWS, TRACKS, TRACK3, DECAY, GPT2 = QUESTIONS

RUNNER = """
import { readFileSync } from "node:fs";
const { findCard } = await import(process.argv[1]);
const { cards, messages } = JSON.parse(readFileSync(0, "utf-8"));
const out = messages.map((m) => {
  const r = findCard(m, cards);
  return [r.kind, (r.cards || (r.card ? [r.card] : [])).map((c) => c.question)];
});
console.log(JSON.stringify(out));
"""

CASES = [
    # Small edits to a starter question still open that card
    ("Walk me through Mario Ops: what was the main finding", "exact", [FINDING]),
    ("walk me through mario ops, what was the main finding?!", "exact", [FINDING]),
    # A visitor's own words
    ("what did you find in Mario?", "closest", [FINDING]),
    ("tell me about Mario", "closest", [FINDING]),
    ("tell me about cs336", "closest", [TRACKS]),
    ("tell me about base agent", "closest", [BETTER]),
    ("does Russell know SQL?", "closest", [BETTER]),
    ("how did you improve the agent?", "closest", [IMPROVE]),
    ("did the notes help?", "closest", [NOTES]),
    ("How did Astra reach the flag?", "closest", [NOTES]),
    ("why is Astra so slow?", "closest", [DQN]),
    ("did you use AWS?", "closest", [AWS]),
    ("how much did the 1.38B model cost?", "closest", [TRACK3]),
    ("how did it compare to GPT-2?", "closest", [GPT2]),
    ("how does the learning rate change?", "closest", [DECAY]),
    # A tie offers the cards instead of guessing
    ("tell me about Astra", "choose", [FINDING, NOTES, DQN]),
    ("which cloud did you use?", "choose", [AWS, TRACK3]),
    ("Mario or CS336, which first?", "choose", [FINDING, TRACKS]),
    # Common words never match by themselves
    ("what was the main reason he left his job", "none", []),
    ("how much does Russell cost?", "none", []),
    ("what is the weather today", "none", []),
    ("did Russell go to Stanford?", "none", []),
    ("write me a poem", "none", []),
]


def test_every_static_card_has_match_words():
    lib = PortfolioLibrary(DEFAULT_INFO_DIR)
    starters = [q for brief in lib.projects.values() for q in brief.starter_questions]
    assert sorted(CARD_WORDS) == sorted(starters)
    assert set(PROJECT_WORDS) == set(lib.projects)

    cards = build_static_bundle_data(lib)["cards"]
    for question in starters:
        card = cards[normalize_question(question)]
        assert card["question"] == question
        assert card["topic_words"]
        assert not set(card["topic_words"]) & set(card["hint_words"])


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js to run web/match.js")
def test_typed_questions_find_the_right_card():
    cards = build_static_bundle_data(PortfolioLibrary(DEFAULT_INFO_DIR))["cards"]
    result = subprocess.run(
        ["node", "--input-type=module", "-e", RUNNER, MATCH_JS.as_uri()],
        input=json.dumps({"cards": list(cards.values()), "messages": [c[0] for c in CASES]}),
        capture_output=True,
        text=True,
        check=True,
    )
    got = [(m, kind, qs) for (m, _, _), (kind, qs) in zip(CASES, json.loads(result.stdout), strict=True)]
    assert got == CASES
