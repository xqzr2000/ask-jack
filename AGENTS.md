# Working in ask-jack

`ask-jack` is Russell's public portfolio showcase, live at `https://xqzr2000.github.io/ask-jack/` as a static site of ready-made cards built from `info/` and `src/ask_jack/static_cards.py`. The live AI server (`src/ask_jack/server.py`, `agent.py`, `llm.py`) stays in the repo as parked code; do not split the repo or deploy a live backend unless Russell asks.

Read `jack-knows-it-all/plans/ask-jack/plan.md` (private repo) before planning changes, and never link to it from public files.

## Hard rules

1. **Read-only public showcase only.** Never add Jupyter kernels, shell/code execution, file uploads, private data, or links to private repos. Every showcased project lives in `info/<slug>/brief.md` + `info/<slug>/assets/`.
2. **Protect the static-site UX.** Keep the tap -> composer -> Send flow, the "Static preview" label, and the "Woof, don't know" card as they are unless Russell asks to change them. Every static card needs `PROJECT_WORDS` and `CARD_WORDS` in `src/ask_jack/static_cards.py`, and every percentage and filename on a card must appear in its project's `brief.md`.
3. **Keep public copy neutral.** Describe each project, what it found, and what comes next. Name no target employer, avoid cover-letter framing, and do not use em-dashes (U+2014).
4. **Never commit secrets.** Keep `ZAI_API_KEY`, `GEMINI_API_KEY`, `.env`, and any cloud keys out of git.
5. **PRs only.** Never push directly to `main` or merge without Russell's review.
6. **Verify before claiming done.** Run `uv run ruff check src tests scripts`, `uv run pytest -v`, and `uv run python scripts/build_static_site.py --out _site` and report exact results.
