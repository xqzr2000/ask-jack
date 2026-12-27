"""Budget circuit-breaker, input bounds, and sliding-window rate limiter.

Uses a clean BudgetStore protocol so Codespaces/local runs use an atomic in-memory
store while Milestone 2 Cloud Run deployment can swap in a Firestore-backed store
without changing the agent or API routes.
"""

from __future__ import annotations

import hashlib
import os
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class GuardrailConfig:
    max_input_chars: int = 800
    max_turns_per_session: int = 12
    max_requests_per_hour: int = 20
    budget_cap_usd: float = 10.0
    budget_hard_stop_usd: float = 9.50
    budget_warning_usd: float = 7.00

    @classmethod
    def from_env(cls) -> GuardrailConfig:
        cap = float(os.getenv("ASK_JACK_BUDGET_CAP_USD", "10.0"))
        hard = float(os.getenv("ASK_JACK_BUDGET_HARD_STOP_USD", str(max(0.0, cap - 0.50))))
        warn = float(os.getenv("ASK_JACK_BUDGET_WARN_USD", str(round(cap * 0.70, 2))))
        return cls(
            max_input_chars=int(os.getenv("ASK_JACK_MAX_INPUT_CHARS", "800")),
            max_turns_per_session=int(os.getenv("ASK_JACK_MAX_TURNS_PER_SESSION", "12")),
            max_requests_per_hour=int(os.getenv("ASK_JACK_MAX_REQUESTS_PER_HOUR", "20")),
            budget_cap_usd=cap,
            budget_hard_stop_usd=hard,
            budget_warning_usd=warn,
        )


@dataclass(frozen=True)
class BudgetSnapshot:
    spent_usd: float
    total_tokens: int
    cap_usd: float
    hard_stop_usd: float
    warning_usd: float

    @property
    def paused(self) -> bool:
        return self.spent_usd >= self.hard_stop_usd

    @property
    def warning_reached(self) -> bool:
        return self.spent_usd >= self.warning_usd


class BudgetStore(Protocol):
    def snapshot(self) -> BudgetSnapshot: ...
    def record_usage(self, cost_usd: float, tokens: int) -> BudgetSnapshot: ...


class InMemoryBudgetStore:
    """Thread-safe local spend tracker (Milestone 2 adds FirestoreBudgetStore)."""

    def __init__(self, config: GuardrailConfig) -> None:
        self._config = config
        self._lock = threading.Lock()
        self._spent_usd = 0.0
        self._total_tokens = 0

    def snapshot(self) -> BudgetSnapshot:
        with self._lock:
            return BudgetSnapshot(
                spent_usd=round(self._spent_usd, 6),
                total_tokens=self._total_tokens,
                cap_usd=self._config.budget_cap_usd,
                hard_stop_usd=self._config.budget_hard_stop_usd,
                warning_usd=self._config.budget_warning_usd,
            )

    def record_usage(self, cost_usd: float, tokens: int) -> BudgetSnapshot:
        with self._lock:
            self._spent_usd += max(0.0, cost_usd)
            self._total_tokens += max(0, tokens)
            return BudgetSnapshot(
                spent_usd=round(self._spent_usd, 6),
                total_tokens=self._total_tokens,
                cap_usd=self._config.budget_cap_usd,
                hard_stop_usd=self._config.budget_hard_stop_usd,
                warning_usd=self._config.budget_warning_usd,
            )


class SlidingWindowRateLimiter:
    """In-memory per-client hourly rate limiter keyed on hashed client IDs."""

    def __init__(self, max_requests: int, window_seconds: int = 3600) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    @staticmethod
    def hash_key(raw_key: str) -> str:
        return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:16]

    def allow(self, raw_key: str, *, now: float | None = None) -> bool:
        ts = time.monotonic() if now is None else now
        key = self.hash_key(raw_key)
        cutoff = ts - self.window_seconds
        with self._lock:
            bucket = self._buckets.setdefault(key, deque())
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                return False
            bucket.append(ts)
            return True
