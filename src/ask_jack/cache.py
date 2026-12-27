"""Bounded in-memory response cache for speedy repeat reads and zero-token starter hits."""

from __future__ import annotations

import copy
import re
import threading
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any

from ask_jack.portfolio import PortfolioLibrary

_DEICTIC_START_RE = re.compile(
    r"^(?:tell me more|more about (?:that|this|it)|why\??|how so\??|explain (?:that|this|it)|and\b|what about (?:that|this|it))",
    re.IGNORECASE,
)


def normalize_question(text: str) -> str:
    return " ".join(text.strip().lower().split())


def is_cacheable_question(
    text: str,
    *,
    turns_used: int,
    library: PortfolioLibrary,
) -> bool:
    """Allow caching for standalone/first-turn questions and self-contained project queries.

    Avoid caching short pronoun-dependent follow-ups like 'why?' or 'tell me more'
    that depend on prior conversation turns.
    """
    norm = normalize_question(text)
    if not norm:
        return False
    if turns_used == 0:
        return True
    if _DEICTIC_START_RE.match(norm):
        return False
    for brief in library.projects.values():
        if any(normalize_question(q) == norm for q in brief.starter_questions):
            return True
    if library.match_projects_in_text(text):
        return True
    return len(norm) >= 24


@dataclass(frozen=True)
class CachedAnswer:
    reply: str
    card: dict[str, Any]
    tools_used: list[str]
    assets: list[dict[str, str]]
    stop_reason: str


class AnswerCache:
    """Thread-safe LRU cache keyed on (provider, model, normalized_question)."""

    def __init__(self, *, max_entries: int = 64, enabled: bool = True) -> None:
        self.max_entries = max(1, max_entries)
        self.enabled = enabled
        self._lock = threading.Lock()
        self._entries: OrderedDict[tuple[str, str, str], CachedAnswer] = OrderedDict()
        self._hits = 0

    def _make_key(self, provider: str, model: str, question: str) -> tuple[str, str, str]:
        return (provider.lower(), model.lower(), normalize_question(question))

    def get(self, provider: str, model: str, question: str) -> CachedAnswer | None:
        if not self.enabled:
            return None
        key = self._make_key(provider, model, question)
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None
            self._entries.move_to_end(key)
            self._hits += 1
            return CachedAnswer(
                reply=entry.reply,
                card=copy.deepcopy(entry.card),
                tools_used=list(entry.tools_used),
                assets=copy.deepcopy(entry.assets),
                stop_reason=entry.stop_reason,
            )

    def put(self, provider: str, model: str, question: str, answer: CachedAnswer) -> None:
        if not self.enabled:
            return
        key = self._make_key(provider, model, question)
        stored = CachedAnswer(
            reply=answer.reply,
            card=copy.deepcopy(answer.card),
            tools_used=list(answer.tools_used),
            assets=copy.deepcopy(answer.assets),
            stop_reason=answer.stop_reason,
        )
        with self._lock:
            self._entries[key] = stored
            self._entries.move_to_end(key)
            while len(self._entries) > self.max_entries:
                self._entries.popitem(last=False)

    def stats(self) -> dict[str, int | bool]:
        with self._lock:
            return {
                "enabled": self.enabled,
                "entries": len(self._entries),
                "hits": self._hits,
            }
