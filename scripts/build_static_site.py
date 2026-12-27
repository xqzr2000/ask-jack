"""Build a self-contained static GitHub Pages bundle for Ask Jack.

Usage:
    uv run python scripts/build_static_site.py --out _site
    # or without uv (e.g. in GitHub Actions with PyYAML installed):
    PYTHONPATH=src python3 scripts/build_static_site.py --out _site
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from ask_jack.portfolio import DEFAULT_INFO_DIR, PortfolioLibrary
from ask_jack.static_cards import build_static_bundle_data

REPO_ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = REPO_ROOT / "web"


def build_static_site(out_dir: Path, *, info_dir: Path | None = None) -> dict[str, int]:
    """Generate a static, subpath-safe site ready for GitHub Pages."""
    out = out_dir.resolve()
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)

    # 1. Copy static web assets (CSS, JS, Jack cutouts)
    for item in WEB_DIR.iterdir():
        if not item.is_file():
            continue
        if item.name == "index.html":
            continue
        shutil.copy2(item, out / item.name)

    # 2. Rewrite index.html with relative paths and explicit static-mode attribute
    html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    html = html.replace('href="/static/', 'href="./')
    html = html.replace('src="/static/', 'src="./')
    html = html.replace("<body>", '<body data-ask-jack-mode="static">', 1)
    (out / "index.html").write_text(html, encoding="utf-8")

    # 3. Copy verified project visuals under assets/<slug>/
    library = PortfolioLibrary(info_dir or DEFAULT_INFO_DIR)
    asset_count = 0
    for brief in library.projects.values():
        dest_dir = out / "assets" / brief.slug
        dest_dir.mkdir(parents=True, exist_ok=True)
        for asset in brief.assets:
            shutil.copy2(asset.local_path, dest_dir / asset.file)
            asset_count += 1

    # 4. Write curated static-data.json + .nojekyll
    bundle = build_static_bundle_data(library)
    (out / "static-data.json").write_text(
        json.dumps(bundle, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (out / ".nojekyll").write_text("", encoding="utf-8")

    return {
        "projects": len(bundle["projects"]),
        "cards": len(bundle["cards"]),
        "assets": asset_count,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build static GitHub Pages bundle for Ask Jack.")
    parser.add_argument("--out", default="_site", help="Output directory (default: _site)")
    args = parser.parse_args()

    stats = build_static_site(Path(args.out))
    print(
        f"Built static Ask Jack site in {args.out}/ "
        f"({stats['projects']} projects, {stats['cards']} curated cards, {stats['assets']} assets)."
    )


if __name__ == "__main__":
    main()
