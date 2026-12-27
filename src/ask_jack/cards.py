"""Structured Spotlight Card parsing and verified-asset selection for Ask Jack."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from ask_jack.portfolio import PortfolioLibrary, ProjectBrief

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL | re.IGNORECASE)
_ASSET_URL_SLUG_RE = re.compile(r"^/assets/([a-z0-9-]+)/(?:[^/]+)$")
_MAX_METRICS = 3
_MAX_BULLETS = 3
_MAX_SPOTLIGHT_ASSETS = 2
_MAX_FOLLOW_UPS = 3


@dataclass(frozen=True)
class CardMetric:
    label: str
    value: str

    def to_dict(self) -> dict[str, str]:
        return {"label": self.label, "value": self.value}


@dataclass(frozen=True)
class AnswerCard:
    headline: str
    metrics: list[CardMetric] = field(default_factory=list)
    bullets: list[str] = field(default_factory=list)
    details: str = ""
    project_slug: str | None = None
    project_title: str | None = None
    repo_url: str | None = None
    reflection_url: str | None = None
    spotlight_assets: list[dict[str, str]] = field(default_factory=list)
    all_assets: list[dict[str, str]] = field(default_factory=list)
    follow_ups: list[str] = field(default_factory=list)
    action: dict[str, str] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "headline": self.headline,
            "metrics": [m.to_dict() for m in self.metrics],
            "bullets": list(self.bullets),
            "details": self.details,
            "project_slug": self.project_slug,
            "project_title": self.project_title,
            "repo_url": self.repo_url,
            "reflection_url": self.reflection_url,
            "spotlight_assets": list(self.spotlight_assets),
            "all_assets": list(self.all_assets),
            "follow_ups": list(self.follow_ups),
            "action": dict(self.action) if self.action else None,
        }

    def to_plain_reply(self) -> str:
        """Render a concise plain-Markdown summary for backwards-compatible callers."""
        parts = [self.headline]
        if self.bullets:
            parts.append("\n".join(f"- {b}" for b in self.bullets))
        if self.details:
            parts.append(self.details)
        return "\n\n".join(p for p in parts if p).strip()


def _clean_text(value: Any, *, max_len: int = 400) -> str:
    text = str(value or "").strip()
    text = text.replace("\u2014", ", ")
    return text[:max_len].strip()


def _extract_json_object(raw: str) -> dict[str, Any] | None:
    text = raw.strip()
    if not text:
        return None

    fence = _JSON_FENCE_RE.search(text)
    candidates = [fence.group(1)] if fence else []
    if text.startswith("{") and text.endswith("}"):
        candidates.append(text)
    else:
        first = text.find("{")
        last = text.rfind("}")
        if first != -1 and last > first:
            candidates.append(text[first : last + 1])

    for cand in candidates:
        try:
            parsed = json.loads(cand)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict) and any(
            k in parsed for k in ("headline", "bullets", "details", "metrics")
        ):
            return parsed
    return None


def _pick_default_spotlight_assets(
    question: str,
    available_assets: list[dict[str, str]],
) -> list[dict[str, str]]:
    """Deterministically choose 1 relevant visual when the model omits asset_files."""
    if not available_assets:
        return []
    q_terms = set(re.findall(r"[a-z0-9]+", question.lower()))
    keyword_boosts: dict[str, tuple[str, ...]] = {
        "v3_loop.svg": ("harness", "loop", "notes", "prompt", "architecture", "v3"),
        "ddqn.png": ("dqn", "colab", "live", "speed", "fast", "latency", "ms"),
        "run1_landing.png": ("death", "deaths", "fail", "failure", "goomba", "landing"),
        "astra-notes-on.png": ("notes", "enabled", "on"),
        "astra-notes-off.png": ("disabled", "off", "without", "ablation"),
        "comparison.png": ("main", "finding", "compare", "comparison", "overview", "walk"),
        "stage2_training_curves.png": ("decay", "wsd", "stage", "124m", "10b", "fineweb", "curves", "scale", "tracks", "walk"),
        "inference_progress.png": ("hellaswag", "gpt2", "gpt", "checkpoint", "compare", "factual", "probes"),
        "sst5_accuracy.png": ("sst5", "sst", "lora", "sentiment", "finetune", "finetuning", "probe"),
        "lr_sweep.png": ("sweep", "learning", "rate", "lr", "spike", "stability"),
        "tinystories_curves.png": ("tinystories", "story", "stories", "22m", "track", "t4"),
    }

    best_score = -1
    best_asset = available_assets[0]
    for asset in available_assets:
        fname = asset.get("file", "")
        cap_terms = set(re.findall(r"[a-z0-9]+", asset.get("caption", "").lower()))
        score = len(q_terms & cap_terms)
        for kw in keyword_boosts.get(fname, ()):
            if kw in q_terms:
                score += 3
        if score > best_score:
            best_score = score
            best_asset = asset
    return [best_asset]


def _select_verified_assets(
    requested_files: list[str],
    available_assets: list[dict[str, str]],
    question: str,
) -> list[dict[str, str]]:
    if not available_assets:
        return []
    by_name = {a.get("file", "").lower(): a for a in available_assets if a.get("file")}
    selected: list[dict[str, str]] = []
    seen: set[str] = set()
    for raw_name in requested_files:
        key = str(raw_name or "").strip().lower()
        asset = by_name.get(key)
        if asset and key not in seen:
            seen.add(key)
            selected.append(asset)
        if len(selected) >= _MAX_SPOTLIGHT_ASSETS:
            break
    if selected:
        return selected
    return _pick_default_spotlight_assets(question, available_assets)


def _infer_project(
    requested_slug: str | None,
    available_assets: list[dict[str, str]],
    library: PortfolioLibrary,
) -> ProjectBrief | None:
    if requested_slug:
        found = library.get(requested_slug)
        if found is not None:
            return found
    for asset in available_assets:
        match = _ASSET_URL_SLUG_RE.match(asset.get("url", ""))
        if match:
            found = library.get(match.group(1))
            if found is not None:
                return found
    return None


def _default_follow_ups(project: ProjectBrief | None, library: PortfolioLibrary) -> list[str]:
    if project is not None and project.starter_questions:
        return list(project.starter_questions[:_MAX_FOLLOW_UPS])
    collected: list[str] = []
    for brief in library.projects.values():
        for q in brief.starter_questions:
            if q not in collected:
                collected.append(q)
            if len(collected) >= _MAX_FOLLOW_UPS:
                return collected
    return collected


def _parse_plain_fallback(
    raw_text: str,
    *,
    question: str,
    available_assets: list[dict[str, str]],
    library: PortfolioLibrary,
) -> AnswerCard:
    cleaned = raw_text.replace("\u2014", ", ").strip()
    lines = [line.strip() for line in cleaned.splitlines() if line.strip()]

    headline = ""
    bullets: list[str] = []
    detail_lines: list[str] = []

    for line in lines:
        if line.startswith(("- ", "* ", "• ")):
            bullet_text = line[2:].strip()
            if len(bullets) < _MAX_BULLETS:
                bullets.append(bullet_text)
            else:
                detail_lines.append(line)
        elif not headline:
            candidate = line.lstrip("#").strip()
            # Keep headline punchy: split off the first sentence if a long paragraph arrived
            sentence_match = re.match(r"^(.+?[.!?])(?:\s+(.+))?$", candidate)
            if sentence_match and len(candidate) > 130:
                headline = sentence_match.group(1).strip()
                rest = (sentence_match.group(2) or "").strip()
                if rest:
                    detail_lines.append(rest)
            else:
                headline = candidate[:160]
        else:
            detail_lines.append(line)

    if not headline:
        headline = "Here is what I found in Russell's portfolio."

    project = _infer_project(None, available_assets, library)
    spotlight = _pick_default_spotlight_assets(question, available_assets)

    return AnswerCard(
        headline=headline,
        metrics=[],
        bullets=bullets,
        details="\n\n".join(detail_lines).strip(),
        project_slug=project.slug if project else None,
        project_title=project.title if project else None,
        repo_url=project.repo_url if project else None,
        reflection_url=project.reflection_url if project else None,
        spotlight_assets=spotlight,
        all_assets=list(available_assets),
        follow_ups=_default_follow_ups(project, library),
    )


def parse_answer_card(
    raw_text: str,
    *,
    question: str,
    available_assets: list[dict[str, str]],
    library: PortfolioLibrary,
) -> AnswerCard:
    """Parse structured JSON model output into an AnswerCard with Markdown fallback."""
    data = _extract_json_object(raw_text)
    if data is None:
        return _parse_plain_fallback(
            raw_text,
            question=question,
            available_assets=available_assets,
            library=library,
        )

    headline = _clean_text(data.get("headline"), max_len=160)
    if not headline:
        headline = "Portfolio highlight from Russell's verified records."

    metrics: list[CardMetric] = []
    raw_metrics = data.get("metrics")
    if isinstance(raw_metrics, list):
        for item in raw_metrics:
            if not isinstance(item, dict):
                continue
            label = _clean_text(item.get("label"), max_len=40)
            value = _clean_text(item.get("value"), max_len=40)
            if label and value:
                metrics.append(CardMetric(label=label, value=value))
            if len(metrics) >= _MAX_METRICS:
                break

    bullets: list[str] = []
    raw_bullets = data.get("bullets")
    if isinstance(raw_bullets, list):
        for item in raw_bullets:
            text = _clean_text(item, max_len=240)
            if text:
                bullets.append(text)
            if len(bullets) >= _MAX_BULLETS:
                break

    details = _clean_text(data.get("details"), max_len=1600)

    raw_asset_files = data.get("asset_files")
    requested_files = (
        [str(x) for x in raw_asset_files if x]
        if isinstance(raw_asset_files, list)
        else []
    )
    spotlight_assets = _select_verified_assets(requested_files, available_assets, question)

    requested_slug = _clean_text(data.get("project_slug"), max_len=60) or None
    project = _infer_project(requested_slug, available_assets, library)

    follow_ups: list[str] = []
    raw_follow_ups = data.get("follow_ups")
    if isinstance(raw_follow_ups, list):
        for item in raw_follow_ups:
            q = _clean_text(item, max_len=110)
            if q and q not in follow_ups:
                follow_ups.append(q)
            if len(follow_ups) >= _MAX_FOLLOW_UPS:
                break
    if not follow_ups:
        follow_ups = _default_follow_ups(project, library)

    return AnswerCard(
        headline=headline,
        metrics=metrics,
        bullets=bullets,
        details=details,
        project_slug=project.slug if project else None,
        project_title=project.title if project else None,
        repo_url=project.repo_url if project else None,
        reflection_url=project.reflection_url if project else None,
        spotlight_assets=spotlight_assets,
        all_assets=list(available_assets),
        follow_ups=follow_ups,
    )


def build_identity_card(identity_text: str, library: PortfolioLibrary) -> AnswerCard:
    """Zero-token spotlight card for 'Who are you?' greetings."""
    count = len(library.projects)
    label = "curated project" if count == 1 else "curated projects"
    return AnswerCard(
        headline="Woof, Jack here: Russell's AI portfolio guide.",
        metrics=[
            CardMetric(label="Mode", value="Read-only showcase"),
            CardMetric(label="Loaded", value=f"{count} {label}"),
        ],
        bullets=[
            identity_text,
            "Every number, limitation, and visual comes straight from verified briefs in this repo's `info/` folder.",
            "Pick a floating card or tap a follow-up below to jump straight into a project.",
        ],
        details=(
            "Russell builds these projects with AI agents who write most of the code while "
            "Russell chooses the questions, runs controlled checks, sets budgets, and owns final decisions."
        ),
        follow_ups=_default_follow_ups(None, library),
    )


def build_static_budget_card(library: PortfolioLibrary) -> AnswerCard:
    """Zero-token spotlight card shown when the USD budget cap pauses live calls."""
    bullets = [
        f"**{b.title}**: {b.one_liner}" for b in list(library.projects.values())[:_MAX_BULLETS]
    ]
    return AnswerCard(
        headline="Live replies are paused while the token budget resets.",
        metrics=[CardMetric(label="Mode", value="Static summary")],
        bullets=bullets,
        details=library.static_faq_summary(),
        follow_ups=[],
    )


def build_off_topic_card(headline: str, library: PortfolioLibrary) -> AnswerCard:
    """Zero-token baked reply for questions unrelated to curated info/ projects."""
    count = len(library.projects)
    bullets = [
        f"**{b.title}**: {b.one_liner}" for b in list(library.projects.values())[:_MAX_BULLETS]
    ]
    if not bullets:
        bullets = ["Ask me about Russell's public machine learning and data projects."]
    return AnswerCard(
        headline=headline,
        metrics=[
            CardMetric(label="Scope", value="Showcased repos only"),
            CardMetric(label="Loaded", value=f"{count} {'project' if count == 1 else 'projects'}"),
        ],
        bullets=bullets,
        details=(
            "To keep Ask Jack fast, grounded, and inside its public token budget, Jack only "
            "answers questions about the curated projects in this repo's `info/` folder. "
            "Want to leave a note for Russell instead? Open the Message Board from the top bar."
        ),
        follow_ups=_default_follow_ups(None, library),
        action={"type": "open_board", "label": "Leave a note on the Message Board"},
    )


def build_contact_card(library: PortfolioLibrary) -> AnswerCard:
    """Zero-token spotlight card directing visitors to the moderated Message Board."""
    return AnswerCard(
        headline="Want to reach Russell? Leave a note on the Message Board.",
        metrics=[
            CardMetric(label="Moderation", value="Reviewed by Russell"),
            CardMetric(label="Reply info", value="Kept private"),
        ],
        bullets=[
            "Use the **Message Board** button below (or in the top bar) to leave a public guestbook note or a private message for Russell.",
            "If you leave an email or GitHub handle so Russell can reply, it is **never shown publicly** on the board.",
            "Every new note waits for Russell's approval before appearing publicly, and you can also check his public profile at [github.com/xqzr2000](https://github.com/xqzr2000).",
        ],
        details=(
            "Russell checks the Message Board directly and approves public guestbook notes himself. "
            "Ticking the private checkbox keeps the entire note visible only to Russell."
        ),
        follow_ups=_default_follow_ups(None, library),
        action={"type": "open_board", "label": "Open Message Board"},
    )
