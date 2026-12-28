# Ask Jack

A standalone, read-only interactive portfolio showcase agent built on the ReAct loop from [`Russells_BaseAgent`](https://github.com/xqzr2000/Russells_BaseAgent). Visitors can ask Jack about curated public projects stored inside `info/`, inspect verified visual assets directly in the chat UI, or jump in from one-click `?q=...` starter links.

Agents write most of the code in this repository; Russell owns the project direction, curated project briefs, safety guardrails, and every review and merge.

## Current status (v0.1.0, Codespaces test ready)

- **Showcased projects in `info/`:**
  - [`mario-ops`](info/mario-ops/brief.md): Double DQN vs. zero-shot vision-language agents across 21 controlled Super Mario Bros. World 1-1 games (with 6 verified PNG/SVG visuals).
  - [`cs336`](info/cs336/brief.md): three language models trained from random weights, 22.7M to 1.38B parameters.
  - [`baseagent`](info/baseagent/brief.md): improving a data analysis agent step by step, then testing whether the gain was real.
  - *Next to add:* `lab-data-pipeline`, `YouTube-SideKick`, `russells-scout`, and `Qwen4-35B-A3B-Colab-A100`.
- **LLM providers (unified OpenAI-compatible Chat Completions client):**
  - **Z.ai** (`ZAI_API_KEY`, default `glm-5.3-flash`) for Codespaces testing.
  - **Google Gemini API** (`GEMINI_API_KEY`, default `gemini-2.5-flash`) for Google Cloud Run deployment.
  - **Offline preview (`fake`)** automatically activates when no API key is set.
- **Guardrails built in:** read-only tools only (`list_projects`, `get_project_info`, `search_portfolio`), no code execution or file uploads, `?q=` prefills the composer without auto-sending on load, 800-char input limit, 12 turns per session, per-session hourly rate limit, and a USD 9.50 hard stop (for a USD 10 budget) that falls back to zero-token static summaries.

## Quick start in GitHub Codespaces (with Z.ai)

1. In this repository on GitHub, go to **Settings -> Secrets and variables -> Codespaces** and add `ZAI_API_KEY` (or `GEMINI_API_KEY`).
2. Click **Code -> Codespaces -> Create codespace on main**.
3. Wait for the devcontainer to finish `uv sync --all-groups`, then start the server:

```bash
uv run ask-jack
```

4. Open the forwarded port **8000** (*Ask Jack UI*). You can also test `?q=` prefill directly at:
   `/?q=Walk+me+through+Mario+Ops`

## Run locally

```bash
cp .env.example .env
# Add ZAI_API_KEY or GEMINI_API_KEY to .env (or leave empty for offline preview mode)
uv sync --all-groups
uv run pytest -v
uv run ask-jack
```

Switch providers explicitly with `ASK_JACK_PROVIDER=zai`, `ASK_JACK_PROVIDER=gemini`, or `ASK_JACK_PROVIDER=fake` (and optional `ASK_JACK_MODEL`).

## Adding a project to `info/`

Each showcased project is a self-contained folder baked into the container image:

```text
info/
└── <slug>/
    ├── brief.md     # YAML frontmatter + verified summary, results, links, limitations
    └── assets/      # lightweight PNG/SVG visuals listed in brief.md frontmatter
```

On the static site, a visitor's own words are matched to the closest card by plain word matching
in the browser ([`web/match.js`](web/match.js)), with no AI model. Each card needs an entry in
`CARD_WORDS` in [`static_cards.py`](src/ask_jack/static_cards.py): topic words that can match by
themselves, and common hint words that only help choose between cards.

## Repository layout

```text
ask-jack/
├── .devcontainer/devcontainer.json   # Codespaces setup (port 8000)
├── Dockerfile                        # Slim Cloud Run container image
├── info/mario-ops/                   # Curated Mario Ops brief + 6 visuals
├── src/ask_jack/
│   ├── core/                         # Minimal vendored BaseAgent ReAct loop
│   ├── llm.py                        # Unified OpenAI-compatible client (Z.ai + Gemini + Fake)
│   ├── portfolio.py                  # Path-safe info/ loader & search
│   ├── agent.py                      # AskJackAgent(BaseAgent) + grounding check
│   ├── guardrails.py                 # Budget circuit-breaker + rate limiter
│   └── server.py                     # FastAPI app serving API, /assets, and web/
├── web/                              # Lightweight static chat UI (?q= prefill + asset gallery)
└── tests/                            # Offline unit, API, and adversarial guardrail tests
```
