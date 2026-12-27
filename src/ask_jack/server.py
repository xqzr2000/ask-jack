"""FastAPI server for ask-jack (Codespaces and Cloud Run ready)."""

from __future__ import annotations

import os
import time
import uuid
from pathlib import Path
from typing import Any

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ask_jack.agent import IDENTITY_REPLY, AskJackAgent
from ask_jack.cache import AnswerCache, CachedAnswer, is_cacheable_question
from ask_jack.cards import build_identity_card, build_static_budget_card, parse_answer_card
from ask_jack.core.types import LLMClient, ModelSettings
from ask_jack.guardrails import (
    BudgetStore,
    GuardrailConfig,
    InMemoryBudgetStore,
    SlidingWindowRateLimiter,
)
from ask_jack.llm import LLMError, QuotaExceededError, build_llm_from_env
from ask_jack.portfolio import DEFAULT_INFO_DIR, PortfolioLibrary

WEB_DIR = Path(__file__).resolve().parents[2] / "web"


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    card: dict[str, Any]
    provider: str
    model: str
    reasoning_effort: str | None = None
    stop_reason: str
    tools_used: list[str]
    assets: list[dict[str, str]]
    turns_used: int
    max_turns: int
    budget_paused: bool
    cached: bool = False
    latency_ms: int = 0


def _cache_enabled_from_env() -> bool:
    return os.getenv("ASK_JACK_CACHE_ENABLED", "true").strip().lower() not in {
        "0",
        "false",
        "no",
        "off",
    }


def create_app(
    *,
    llm: LLMClient | None = None,
    library: PortfolioLibrary | None = None,
    guardrails: GuardrailConfig | None = None,
    budget_store: BudgetStore | None = None,
    answer_cache: AnswerCache | None = None,
    info_dir: Path | None = None,
) -> FastAPI:
    load_dotenv()
    config = guardrails or GuardrailConfig.from_env()
    store = budget_store or InMemoryBudgetStore(config)
    lib = library or PortfolioLibrary(info_dir or DEFAULT_INFO_DIR)
    active_llm = llm or build_llm_from_env()
    active_cache = answer_cache or AnswerCache(enabled=_cache_enabled_from_env())
    limiter = SlidingWindowRateLimiter(max_requests=config.max_requests_per_hour)
    llm_effort: str | None = getattr(active_llm, "reasoning_effort", None)

    sessions: dict[str, tuple[AskJackAgent, int]] = {}
    app = FastAPI(title="Ask Jack", version="0.3.0")

    @app.get("/healthz")
    async def healthz() -> dict[str, Any]:
        snap = store.snapshot()
        return {
            "status": "ok",
            "provider": active_llm.provider_name,
            "model": active_llm.default_model,
            "reasoning_effort": llm_effort,
            "projects_loaded": sorted(lib.projects.keys()),
            "budget_paused": snap.paused,
            "cache": active_cache.stats(),
        }

    @app.get("/api/projects")
    async def api_projects() -> dict[str, Any]:
        snap = store.snapshot()
        return {
            "provider": active_llm.provider_name,
            "model": active_llm.default_model,
            "reasoning_effort": llm_effort,
            "max_input_chars": config.max_input_chars,
            "max_turns_per_session": config.max_turns_per_session,
            "budget_paused": snap.paused,
            "projects": lib.list_summaries(),
        }

    @app.get("/assets/{slug}/{filename}")
    async def serve_project_asset(slug: str, filename: str) -> FileResponse:
        path = lib.resolve_asset(slug, filename)
        if path is None:
            raise HTTPException(status_code=404, detail="Asset not found.")
        return FileResponse(path)

    @app.post("/api/chat", response_model=ChatResponse)
    async def api_chat(req: ChatRequest, request: Request) -> ChatResponse | JSONResponse:
        started = time.perf_counter()
        text = req.message.strip()
        if not text:
            raise HTTPException(status_code=400, detail="Message cannot be empty.")
        if len(text) > config.max_input_chars:
            raise HTTPException(
                status_code=400,
                detail=f"Message exceeds the {config.max_input_chars}-character limit.",
            )

        client_host = request.client.host if request.client else "unknown"
        sid = (req.session_id or "").strip() or uuid.uuid4().hex[:12]

        if not limiter.allow(f"{client_host}:{sid}"):
            raise HTTPException(
                status_code=429,
                detail="Rate limit reached for this session. Please try again later.",
            )

        snap = store.snapshot()
        if snap.paused:
            static_card = build_static_budget_card(lib)
            return ChatResponse(
                session_id=sid,
                reply=lib.static_faq_summary(),
                card=static_card.to_dict(),
                provider="static",
                model="budget-cap-fallback",
                reasoning_effort=None,
                stop_reason="budget_cap",
                tools_used=[],
                assets=[],
                turns_used=0,
                max_turns=config.max_turns_per_session,
                budget_paused=True,
                cached=False,
                latency_ms=int((time.perf_counter() - started) * 1000),
            )

        agent, turns = sessions.get(sid, (None, 0))  # type: ignore[assignment]
        if agent is None:
            agent = AskJackAgent(
                llm=active_llm,
                library=lib,
                settings=ModelSettings(model=active_llm.default_model, max_output_tokens=900),
            )
            turns = 0

        # Instant zero-token cache hit for repeat reads of standalone/starter questions
        if is_cacheable_question(text, turns_used=turns, library=lib):
            hit = active_cache.get(active_llm.provider_name, active_llm.default_model, text)
            if hit is not None:
                agent.history.append({"role": "user", "content": text})
                agent.history.append({"role": "assistant", "content": hit.reply})
                sessions[sid] = (agent, turns)
                return ChatResponse(
                    session_id=sid,
                    reply=hit.reply,
                    card=hit.card,
                    provider=active_llm.provider_name,
                    model=active_llm.default_model,
                    reasoning_effort=llm_effort,
                    stop_reason="cache_hit",
                    tools_used=hit.tools_used,
                    assets=hit.assets,
                    turns_used=turns,
                    max_turns=config.max_turns_per_session,
                    budget_paused=snap.paused,
                    cached=True,
                    latency_ms=max(1, int((time.perf_counter() - started) * 1000)),
                )

        if turns >= config.max_turns_per_session:
            raise HTTPException(
                status_code=429,
                detail=(
                    f"Session reached the {config.max_turns_per_session}-turn limit. "
                    "Start a fresh session to continue."
                ),
            )

        try:
            result = await agent.run_turn(text)
        except QuotaExceededError as exc:
            raise HTTPException(status_code=429, detail=str(exc)) from exc
        except LLMError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        turns_before = turns
        turns += 1
        sessions[sid] = (agent, turns)
        updated_snap = store.record_usage(
            result.usage.estimated_cost_usd, result.usage.total_tokens
        )

        if result.stop_reason == "identity_shortcut":
            card = build_identity_card(IDENTITY_REPLY, lib)
            reply_text = result.final_text
        else:
            card = parse_answer_card(
                result.final_text,
                question=text,
                available_assets=result.assets,
                library=lib,
            )
            reply_text = card.to_plain_reply()
            if result.stop_reason == "completed" and is_cacheable_question(
                text, turns_used=turns_before, library=lib
            ):
                active_cache.put(
                    active_llm.provider_name,
                    active_llm.default_model,
                    text,
                    CachedAnswer(
                        reply=reply_text,
                        card=card.to_dict(),
                        tools_used=list(result.tools_used),
                        assets=list(card.spotlight_assets),
                        stop_reason=result.stop_reason,
                    ),
                )

        return ChatResponse(
            session_id=sid,
            reply=reply_text,
            card=card.to_dict(),
            provider=active_llm.provider_name,
            model=active_llm.default_model,
            reasoning_effort=llm_effort,
            stop_reason=result.stop_reason,
            tools_used=result.tools_used,
            assets=card.spotlight_assets,
            turns_used=turns,
            max_turns=config.max_turns_per_session,
            budget_paused=updated_snap.paused,
            cached=False,
            latency_ms=int((time.perf_counter() - started) * 1000),
        )

    if WEB_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")

        @app.get("/")
        async def index() -> FileResponse:
            return FileResponse(WEB_DIR / "index.html")

    return app


def main() -> None:
    port = int(os.getenv("PORT", "8000"))
    host = os.getenv("HOST", "0.0.0.0")
    uvicorn.run(create_app(), host=host, port=port)


if __name__ == "__main__":
    main()
