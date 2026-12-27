# Working in ask-jack

`ask-jack` is Russell's standalone public portfolio showcase agent, built on the lean ReAct loop from `Russells_BaseAgent`.

## Hard rules

1. **Read-only public showcase only.** Never add Jupyter kernels, shell/code execution, file uploads, private data, or links to private repos. Every showcased project lives in `info/<slug>/brief.md` + `info/<slug>/assets/`.
2. **Keep public copy neutral.** Describe each project, what it found, and what comes next. Name no target employer, avoid cover-letter framing, and do not use em-dashes (U+2014).
3. **Never commit secrets.** Keep `ZAI_API_KEY`, `GEMINI_API_KEY`, `.env`, and any cloud keys out of git.
4. **PRs only after initial scaffold.** Never push directly to `main` or merge without Russell's review.
5. **Verify before claiming done.** Run `uv run ruff check src tests` and `uv run pytest -v` and report exact results.
