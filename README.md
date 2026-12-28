# Ask Jack

**Live site:** [xqzr2000.github.io/ask-jack](https://xqzr2000.github.io/ask-jack/)

A standalone, read-only portfolio showcase of ready-made cards covering Russell's public machine learning and data projects. Visitors can tap a starter card, jump in from a `?q=...` link, or type a question in their own words to open the closest card with verified results, figures, and caveats. Contact goes through public GitHub issues.

Agents write most of the code in this repository; Russell owns the project direction, curated project briefs, safety guardrails, and every review and merge.

## Live static site (GitHub Pages)

- **Showcased projects in `info/`:**
  - [`baseagent`](info/baseagent/brief.md): improving a data analysis agent step by step (51.1% to 79.3% on 450 DABStep questions), then checking whether the gain carried over to 90 unseen Spider 2.0-Lite questions (4 verified visuals).
  - [`mario-ops`](info/mario-ops/brief.md): Double DQN vs. zero-shot vision-language agents across 21 controlled Super Mario Bros. World 1-1 games (6 verified visuals).
  - [`cs336`](info/cs336/brief.md): three language models trained from random weights, 22.7M to 1.38B parameters (8 verified visuals).
  - *Future projects:* open (adding new cards is paused for now).
- **How it works:** [`scripts/build_static_site.py`](scripts/build_static_site.py) compiles `info/*/brief.md`, curated cards from [`src/ask_jack/static_cards.py`](src/ask_jack/static_cards.py), and [`web/`](web/) into a self-contained static bundle deployed by [`.github/workflows/pages.yml`](.github/workflows/pages.yml).
- **In-browser matching:** When a visitor types their own words, [`web/match.js`](web/match.js) matches them to the closest card using plain word lists (`PROJECT_WORDS` and `CARD_WORDS` in [`src/ask_jack/static_cards.py`](src/ask_jack/static_cards.py)) with no AI model or backend call. Every number and filename on every card is verified against its `brief.md` by [`tests/test_static_site.py`](tests/test_static_site.py).

## Build and test locally

```bash
uv sync --all-groups
uv run ruff check src tests scripts
uv run pytest -v
uv run python scripts/build_static_site.py --out _site
```

`pytest` also runs [`web/match.js`](web/match.js) with Node.js when `node` is installed.

## Adding a project to `info/`

Each showcased project is a self-contained folder:

```text
info/
└── <slug>/
    ├── brief.md     # YAML frontmatter + verified summary, results, links, limitations
    └── assets/      # lightweight PNG/SVG visuals listed in brief.md frontmatter
```

To publish a project on the static site, add its folder under `info/<slug>/`, define its ready-made cards in [`src/ask_jack/static_cards.py`](src/ask_jack/static_cards.py), and add its `PROJECT_WORDS` and `CARD_WORDS` entries (topic words that can match by themselves, and common hint words that only help choose between cards).

## Parked: live AI server

The repository also keeps the FastAPI + ReAct server built on the lean loop from [`Russells_BaseAgent`](https://github.com/xqzr2000/Russells_BaseAgent), parked with no live deployment date. It supports Z.ai (`ZAI_API_KEY`, default `glm-5.3-flash`), Google Gemini API (`GEMINI_API_KEY`, default `gemini-2.5-flash`), and an offline `fake` fallback when no API key is set, along with read-only tools (`list_projects`, `get_project_info`, `search_portfolio`), `?q=` prefill without auto-send, session/rate limits, a USD 9.50 hard stop, and a moderated message board.

To run it locally or in GitHub Codespaces (port **8000**):

```bash
cp .env.example .env
# Optional: add ZAI_API_KEY or GEMINI_API_KEY to .env (leave empty for offline fake mode)
uv sync --all-groups
uv run ask-jack
```

Switch providers explicitly with `ASK_JACK_PROVIDER=zai`, `ASK_JACK_PROVIDER=gemini`, or `ASK_JACK_PROVIDER=fake` (and optional `ASK_JACK_MODEL`).

## Repository layout

```text
ask-jack/
├── .github/workflows/
│   ├── ci.yml                        # PR checks: ruff, pytest (with Node.js), static build
│   └── pages.yml                     # Verify and deploy static bundle to GitHub Pages
├── .devcontainer/devcontainer.json   # Codespaces setup (port 8000)
├── Dockerfile                        # Container image for the parked FastAPI server
├── info/
│   ├── baseagent/                    # Curated BaseAgent brief + 4 visuals
│   ├── cs336/                        # Curated CS336 brief + 8 visuals
│   └── mario-ops/                    # Curated Mario Ops brief + 6 visuals
├── scripts/
│   ├── build_static_site.py          # Static GitHub Pages bundle builder
│   └── make_track3_charts.py         # Reproducible CS336 Track 3 chart generator
├── src/ask_jack/
│   ├── static_cards.py               # Curated static cards, PROJECT_WORDS, and CARD_WORDS
│   ├── portfolio.py                  # Path-safe info/ loader and search
│   ├── cards.py                      # Spotlight Card schema and fallback builders
│   ├── agent.py                      # Parked AskJackAgent(BaseAgent) + grounding check
│   ├── core/                         # Minimal vendored BaseAgent ReAct loop
│   ├── llm.py                        # OpenAI-compatible client (Z.ai, Gemini, Fake)
│   ├── scope.py                      # Zero-token scope guard and contact detector
│   ├── guardrails.py                 # Budget circuit-breaker and rate limiter
│   ├── cache.py                      # In-memory response cache
│   ├── messages.py                   # Moderated message board store
│   └── server.py                     # Parked FastAPI app serving API, /assets, and web/
├── web/                              # Static showcase UI, Jack visuals, and match.js
└── tests/                            # Unit, grounding, closest-card, API, and guardrail tests
```
