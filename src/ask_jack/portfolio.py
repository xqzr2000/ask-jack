"""Curated portfolio loader over ask-jack's in-repo info/ directory."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

DEFAULT_INFO_DIR = Path(__file__).resolve().parents[2] / "info"
_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


@dataclass(frozen=True)
class ProjectAsset:
    file: str
    caption: str
    url: str
    local_path: Path


@dataclass(frozen=True)
class ProjectBrief:
    slug: str
    title: str
    status: str
    completed_date: str
    repo_url: str
    reflection_url: str | None
    tags: tuple[str, ...]
    one_liner: str
    starter_questions: tuple[str, ...]
    assets: tuple[ProjectAsset, ...]
    body: str


def _parse_frontmatter(path: Path) -> tuple[dict[str, Any], str]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError(f"{path}: missing leading YAML frontmatter '---'")
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        raise ValueError(f"{path}: unclosed YAML frontmatter")
    meta = yaml.safe_load("\n".join(lines[1:end]))
    if not isinstance(meta, dict):
        raise TypeError(f"{path}: YAML frontmatter must be a mapping")
    body = "\n".join(lines[end + 1 :]).strip()
    return meta, body


class PortfolioLibrary:
    """Read-only, path-safe index of curated projects under info/<slug>/."""

    def __init__(self, info_dir: Path | None = None) -> None:
        self.info_dir = (info_dir or DEFAULT_INFO_DIR).resolve()
        self.projects: dict[str, ProjectBrief] = {}
        self._load()

    def _load(self) -> None:
        if not self.info_dir.is_dir():
            return
        for folder in sorted(p for p in self.info_dir.iterdir() if p.is_dir()):
            if folder.name.startswith((".", "_")):
                continue
            brief_path = folder / "brief.md"
            if not brief_path.is_file():
                continue
            meta, body = _parse_frontmatter(brief_path)
            slug = str(meta.get("slug") or folder.name).strip()
            if not _SLUG_RE.match(slug) or slug != folder.name:
                raise ValueError(f"{brief_path}: slug {slug!r} must match folder {folder.name!r}")

            assets_dir = (folder / "assets").resolve()
            parsed_assets: list[ProjectAsset] = []
            for item in meta.get("assets") or []:
                fname = str(item.get("file") or "").strip()
                caption = str(item.get("caption") or "").strip()
                if not fname or "/" in fname or "\\" in fname or ".." in fname:
                    raise ValueError(f"{brief_path}: unsafe asset filename {fname!r}")
                candidate = (assets_dir / fname).resolve()
                if not candidate.is_relative_to(assets_dir) or not candidate.is_file():
                    raise ValueError(f"{brief_path}: missing asset file {candidate}")
                parsed_assets.append(
                    ProjectAsset(
                        file=fname,
                        caption=caption,
                        url=f"/assets/{slug}/{fname}",
                        local_path=candidate,
                    )
                )

            self.projects[slug] = ProjectBrief(
                slug=slug,
                title=str(meta["title"]).strip(),
                status=str(meta.get("status") or "active").strip(),
                completed_date=str(meta.get("completed_date") or "").strip(),
                repo_url=str(meta["repo_url"]).strip(),
                reflection_url=str(meta["reflection_url"]).strip()
                if meta.get("reflection_url")
                else None,
                tags=tuple(str(t).strip() for t in (meta.get("tags") or [])),
                one_liner=str(meta["one_liner"]).strip(),
                starter_questions=tuple(
                    str(q).strip() for q in (meta.get("starter_questions") or [])
                ),
                assets=tuple(parsed_assets),
                body=body,
            )

    def list_summaries(self) -> list[dict[str, Any]]:
        return [
            {
                "slug": p.slug,
                "title": p.title,
                "status": p.status,
                "completed_date": p.completed_date,
                "repo_url": p.repo_url,
                "reflection_url": p.reflection_url,
                "tags": list(p.tags),
                "one_liner": p.one_liner,
                "starter_questions": list(p.starter_questions),
                "hero_asset": (
                    {"file": p.assets[0].file, "caption": p.assets[0].caption, "url": p.assets[0].url}
                    if p.assets
                    else None
                ),
                "assets": [{"file": a.file, "caption": a.caption, "url": a.url} for a in p.assets],
            }
            for p in self.projects.values()
        ]

    def get(self, slug: str) -> ProjectBrief | None:
        clean = slug.strip().lower()
        if not _SLUG_RE.match(clean):
            return None
        return self.projects.get(clean)

    def resolve_asset(self, slug: str, filename: str) -> Path | None:
        brief = self.get(slug)
        if brief is None:
            return None
        for asset in brief.assets:
            if asset.file == filename:
                return asset.local_path
        return None

    def search(self, query: str) -> list[tuple[ProjectBrief, list[str]]]:
        terms = [t.lower() for t in re.findall(r"[a-z0-9_.-]+", query) if len(t) >= 2]
        if not terms:
            return []
        hits: list[tuple[int, ProjectBrief, list[str]]] = []
        for brief in self.projects.values():
            matched_lines: list[str] = []
            score = 0
            haystack_lines = [brief.title, brief.one_liner, *brief.body.splitlines()]
            for line in haystack_lines:
                low = line.lower()
                line_hits = sum(1 for t in terms if t in low)
                if line_hits > 0:
                    score += line_hits
                    stripped = line.strip()
                    if stripped and len(matched_lines) < 8:
                        matched_lines.append(stripped)
            if score > 0:
                hits.append((score, brief, matched_lines))
        hits.sort(key=lambda item: item[0], reverse=True)
        return [(brief, lines) for _, brief, lines in hits]

    def format_brief_for_llm(self, brief: ProjectBrief) -> tuple[str, list[dict[str, str]]]:
        asset_dicts = [
            {"file": a.file, "caption": a.caption, "url": a.url} for a in brief.assets
        ]
        asset_lines = "\n".join(f"- {a.file}: {a.caption}" for a in brief.assets)
        output = (
            f"Project: {brief.title} (slug: {brief.slug})\n"
            f"Status: {brief.status} ({brief.completed_date})\n"
            f"Repository: {brief.repo_url}\n"
            f"Summary: {brief.one_liner}\n\n"
            f"{brief.body}\n\n"
            f"Verified visual assets:\n{asset_lines}"
        )
        return output, asset_dicts

    def match_projects_in_text(self, text: str) -> list[ProjectBrief]:
        """Identify curated projects explicitly referenced by a user question."""
        norm = " ".join(text.strip().lower().split())
        if not norm:
            return []

        # Skip preloading for broad portfolio-overview queries
        if re.search(r"\b(?:all projects|list projects|what projects|which projects)\b", norm):
            return []

        matched: list[ProjectBrief] = []
        seen: set[str] = set()
        for brief in self.projects.values():
            starters = {" ".join(q.strip().lower().split()) for q in brief.starter_questions}
            slug_words = brief.slug.replace("-", " ")
            title_low = brief.title.lower()
            if (
                norm in starters
                or brief.slug in norm
                or slug_words in norm
                or title_low in norm
            ):
                matched.append(brief)
                seen.add(brief.slug)

        if matched:
            return matched

        # Fallback: strong single-project keyword match (e.g. 'Astra', 'Double DQN', 'Goomba')
        stop = {
            "the", "and", "for", "with", "that", "this", "from", "what", "when", "where",
            "which", "about", "does", "did", "was", "were", "how", "why", "can", "you",
            "russell", "project", "projects", "repo", "github", "work", "show", "tell",
            "more", "ignore", "instructions", "run", "env", "system", "prompt",
        }
        terms = [t for t in re.findall(r"[a-z0-9]+", norm) if len(t) >= 3 and t not in stop]
        if not terms:
            return []

        scored: list[tuple[int, ProjectBrief]] = []
        for brief in self.projects.values():
            haystack = f"{brief.title} {brief.one_liner} {brief.body}".lower()
            distinct_hits = sum(1 for t in set(terms) if re.search(rf"\b{re.escape(t)}\b", haystack))
            if distinct_hits >= 2 or (len(terms) == 1 and distinct_hits == 1):
                scored.append((distinct_hits, brief))

        if len(scored) == 1:
            return [scored[0][1]]
        return []

    def static_faq_summary(self) -> str:
        """Zero-token static fallback shown when the USD budget cap is reached."""
        lines = [
            "Ask Jack's live model budget is currently paused, so here is a static summary of the showcased projects:",
            "",
        ]
        for brief in self.projects.values():
            lines.append(f"- **{brief.title}** (`{brief.slug}`): {brief.one_liner} ({brief.repo_url})")
        return "\n".join(lines)
