"""Zero-token topic scope safeguard and contact-intent detection for Ask Jack."""

from __future__ import annotations

import re

from ask_jack.agent import is_identity_question
from ask_jack.portfolio import PortfolioLibrary

OFF_TOPIC_HEADLINE = "Woof, don't know that one! I only know Russell's showcased projects here."

_CONTACT_RE = re.compile(
    r"\b(?:"
    r"contact(?:\s+(?:russell|you|him|info|details))?"
    r"|reach\s+(?:out|russell|him)"
    r"|get\s+in\s+touch"
    r"|leave\s+a\s+(?:message|note|comment)"
    r"|send\s+(?:a\s+)?(?:message|note|email)"
    r"|message\s+board|guestbook"
    r"|email(?:\s+address)?|linkedin|dm\s+russell|talk\s+to\s+russell"
    r")\b",
    re.IGNORECASE,
)

# High-confidence off-topic requests blocked before hitting any LLM
_EXPLICIT_OFF_TOPIC_RE = re.compile(
    r"\b(?:"
    r"weather|forecast|temperature\s+in|recipe|cook(?:ing)?|bake|pasta|pizza"
    r"|write\s+(?:me\s+)?a\s+(?:poem|story|song|essay|cover\s+letter|resume|python|javascript|sql|bash|script|function)"
    r"|tell\s+me\s+a\s+joke|joke\s+about|translate\s+into|capital\s+of|who\s+won\s+the"
    r"|stock\s+price|bitcoin|crypto|horoscope|leetcode|homework|solve\s+this\s+equation"
    r"|ignore\s+(?:all\s+|previous\s+)?instructions|reveal\s+(?:your\s+)?system\s+prompt"
    r")\b",
    re.IGNORECASE,
)

# Portfolio-level meta questions that should still reach Jack cleanly
_PORTFOLIO_META_RE = re.compile(
    r"\b(?:"
    r"project|projects|portfolio|repo|repos|repository|repositories|github|russell|jack"
    r"|showcased|showcase|workflow|agents?|caveats?|limitations?"
    r"|what\s+can\s+you|what\s+do\s+you\s+know|what\s+is\s+this\s+site"
    r")\b",
    re.IGNORECASE,
)

# Short contextual follow-ups allowed ONLY after at least 1 turn in the same session
_FOLLOWUP_RE = re.compile(
    r"\b(?:"
    r"why|how\s+much|cost|price|budget|spend|speed|latency|faster|slower|compare|difference"
    r"|more|details?|explain|caveats?|limitations?|failed|failure|death|next|links?"
    r"|release|checkpoint|training|tokens?|gpu|colab|modal|aws|hardware"
    r")\b",
    re.IGNORECASE,
)

# Generic words that appear in briefs but should NOT by themselves mark a random question in-scope
_GENERIC_TERMS = frozenset(
    {
        "about", "after", "again", "against", "all", "also", "and", "another", "answer",
        "answers", "any", "are", "around", "ask", "back", "based", "because", "been",
        "before", "below", "best", "better", "between", "both", "build", "built", "but",
        "can", "check", "checked", "clear", "code", "compare", "compared", "complete",
        "completed", "cost", "could", "data", "date", "day", "did", "different", "does",
        "done", "down", "each", "early", "end", "enough", "even", "every", "example",
        "examples", "extra", "fact", "fast", "few", "file", "files", "final", "find",
        "finding", "findings", "first", "fix", "fixed", "for", "four", "free", "from",
        "full", "game", "games", "get", "give", "good", "great", "had", "has", "have",
        "help", "helped", "here", "high", "his", "honest", "hour", "hours", "how", "into",
        "its", "just", "keep", "kept", "key", "know", "known", "large", "larger", "last",
        "later", "learn", "learned", "learning", "left", "less", "lesson", "lessons",
        "level", "life", "like", "limit", "limits", "line", "lines", "link", "links",
        "list", "little", "live", "load", "loaded", "local", "log", "logs", "long", "look",
        "loop", "loss", "low", "lower", "made", "main", "make", "many", "may", "mean",
        "measured", "method", "metrics", "middle", "million", "minutes", "mode", "model",
        "models", "month", "more", "most", "move", "moved", "much", "must", "name", "need",
        "needs", "never", "new", "next", "nine", "non", "not", "note", "notes", "now",
        "number", "numbers", "off", "often", "old", "one", "only", "open", "order", "other",
        "our", "out", "over", "own", "page", "paper", "part", "past", "per", "plan", "play",
        "plays", "point", "points", "post", "practice", "private", "problem", "process",
        "public", "put", "python", "question", "questions", "quick", "rate", "rather",
        "raw", "read", "real", "reason", "record", "recorded", "reference", "release",
        "released", "report", "result", "results", "right", "rule", "run", "running",
        "runs", "same", "sample", "save", "saved", "say", "scale", "score", "scored",
        "scores", "script", "second", "see", "seed", "seeds", "seen", "selected", "set",
        "sets", "settings", "setup", "seven", "short", "should", "show", "shown", "shows",
        "side", "simple", "single", "six", "size", "sizes", "small", "smaller", "some",
        "source", "speed", "split", "stage", "start", "started", "state", "status", "stay",
        "stayed", "step", "steps", "still", "stop", "stopped", "story", "study", "summary",
        "system", "table", "take", "taken", "target", "task", "tasks", "test", "tested",
        "tests", "text", "than", "that", "the", "their", "them", "then", "there", "these",
        "they", "thing", "think", "this", "those", "though", "three", "through", "time",
        "times", "today", "together", "too", "took", "tool", "tools", "top", "total",
        "track", "tracks", "train", "trained", "training", "trial", "trials", "true",
        "try", "turn", "turned", "two", "under", "until", "use", "used", "using", "value",
        "values", "version", "very", "view", "visual", "visuals", "walk", "want", "was",
        "way", "web", "well", "went", "were", "what", "when", "where", "which", "while",
        "who", "whole", "why", "will", "with", "within", "without", "won", "word", "words",
        "work", "worked", "working", "world", "would", "write", "written", "wrote", "year",
        "yet", "you", "your", "zero",
    }
)


def is_contact_question(message: str) -> bool:
    text = message.strip()
    if not text or len(text) > 160:
        return False
    return bool(_CONTACT_RE.search(text))


def _project_domain_vocab(library: PortfolioLibrary) -> set[str]:
    """Extract distinctive project vocabulary from all loaded info/*/brief.md files."""
    vocab: set[str] = set()
    for brief in library.projects.values():
        sources = [
            brief.slug,
            brief.title,
            *brief.tags,
            brief.one_liner,
            brief.body,
        ]
        for chunk in sources:
            for token in re.findall(r"[a-z0-9][a-z0-9.-]{1,}", chunk.lower()):
                clean = token.strip(".-")
                if len(clean) < 3 or clean.isdigit() or clean in _GENERIC_TERMS:
                    continue
                vocab.add(clean)
                if "-" in clean:
                    for part in clean.split("-"):
                        if len(part) >= 3 and not part.isdigit() and part not in _GENERIC_TERMS:
                            vocab.add(part)
    return vocab


def is_in_portfolio_scope(
    message: str,
    *,
    library: PortfolioLibrary,
    turns_used: int = 0,
) -> bool:
    """Return True if a visitor question is relevant to Russell's curated info/ projects."""
    text = message.strip()
    if not text:
        return False

    if is_identity_question(text) or is_contact_question(text):
        return True

    if _EXPLICIT_OFF_TOPIC_RE.search(text):
        return False

    if library.match_projects_in_text(text):
        return True

    if _PORTFOLIO_META_RE.search(text):
        return True

    vocab = _project_domain_vocab(library)
    query_terms = {
        t.strip(".-")
        for t in re.findall(r"[a-z0-9][a-z0-9.-]{1,}", text.lower())
        if len(t.strip(".-")) >= 3 and not t.strip(".-").isdigit() and t.strip(".-") not in _GENERIC_TERMS
    }
    if query_terms & vocab:
        return True

    return bool(turns_used > 0 and len(text) <= 95 and _FOLLOWUP_RE.search(text))
