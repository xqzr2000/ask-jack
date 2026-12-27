"""Tests for zero-token off-topic safeguard, contact shortcut, and moderated Message Board."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from ask_jack.core.types import LLMResponse, ModelSettings, Usage
from ask_jack.messages import FileMessageStore
from ask_jack.portfolio import DEFAULT_INFO_DIR, PortfolioLibrary
from ask_jack.scope import OFF_TOPIC_HEADLINE, is_contact_question, is_in_portfolio_scope
from ask_jack.server import create_app


class CountingLLM:
    """Fails loudly if accidentally called when a zero-token safeguard should block."""

    provider_name = "counting"
    default_model = "counting-test"

    def __init__(self) -> None:
        self.calls = 0

    async def chat(
        self,
        messages: list[dict[str, Any]],
        settings: ModelSettings,
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        self.calls += 1
        return LLMResponse(
            message={"role": "assistant", "content": '{"headline": "LLM was called."}'},
            usage=Usage(),
        )


def test_scope_safeguard_blocks_off_topic_and_allows_portfolio_questions():
    lib = PortfolioLibrary(DEFAULT_INFO_DIR)

    # Off-topic prompts must be blocked
    for prompt in (
        "What is the weather in Vancouver today?",
        "Give me a pasta recipe",
        "Write me a Python script to scrape websites",
        "Who won the World Cup?",
        "Tell me a joke about cats",
        "Solve this equation: 2x + 5 = 17",
    ):
        assert is_in_portfolio_scope(prompt, library=lib, turns_used=0) is False, prompt

    # Portfolio & project questions must be allowed
    for prompt in (
        "Walk me through Mario Ops: what was the main finding?",
        "How did Track 3 reach CORE 0.2584 on Modal?",
        "What projects are showcased here?",
        "Did LoRA work well on SST-5?",
        "How do I contact Russell?",
        "Who are you?",
    ):
        assert is_in_portfolio_scope(prompt, library=lib, turns_used=0) is True, prompt

    # Short contextual follow-ups allowed ONLY after turn 0, while explicit off-topic still blocked
    assert is_in_portfolio_scope("How much did it cost?", library=lib, turns_used=1) is True
    assert is_in_portfolio_scope("Write me a poem about dogs", library=lib, turns_used=1) is False

    # Contact intent detection
    assert is_contact_question("How can I contact Russell?") is True
    assert is_contact_question("Can I leave a message?") is True
    assert is_contact_question("Walk me through Mario Ops") is False


def test_api_off_topic_and_contact_shortcuts_use_zero_llm_calls(tmp_path: Path):
    llm = CountingLLM()
    store = FileMessageStore(tmp_path / "messages.json")
    app = create_app(llm=llm, message_store=store, admin_token="secret-owner-token")
    client = TestClient(app)

    # Off-topic question returns baked Woof reply at 0 LLM calls and 0 turns spent
    r_off = client.post("/api/chat", json={"message": "What is the weather in Tokyo?"})
    assert r_off.status_code == 200
    d_off = r_off.json()
    assert d_off["stop_reason"] == "off_topic"
    assert d_off["card"]["headline"] == OFF_TOPIC_HEADLINE
    assert d_off["turns_used"] == 0
    assert llm.calls == 0

    # Contact question returns zero-token Contact Card with Message Board action button
    r_contact = client.post("/api/chat", json={"message": "How can I contact Russell?"})
    assert r_contact.status_code == 200
    d_contact = r_contact.json()
    assert d_contact["stop_reason"] == "contact_shortcut"
    assert d_contact["card"]["action"]["type"] == "open_board"
    assert d_contact["turns_used"] == 0
    assert llm.calls == 0


def test_moderated_message_board_privacy_honeypot_and_owner_flow(tmp_path: Path):
    llm = CountingLLM()
    store = FileMessageStore(tmp_path / "messages.json")
    app = create_app(llm=llm, message_store=store, admin_token="top-secret-token")
    client = TestClient(app)

    # Initially empty public board
    assert client.get("/api/messages").json()["messages"] == []

    # 1. Submit a public guestbook note with private reply email -> starts pending (NOT public yet)
    r_pub = client.post(
        "/api/messages",
        json={
            "name": "Alex",
            "contact": "alex@private.example",
            "message": "Loved the Mario Ops ablation write-up!",
            "is_private": False,
        },
    )
    assert r_pub.status_code == 200
    pub_id = r_pub.json()["id"]
    assert r_pub.json()["status"] == "pending"
    assert client.get("/api/messages").json()["messages"] == []

    # 2. Submit a private note -> stays private even if later touched
    r_priv = client.post(
        "/api/messages",
        json={
            "name": "Jamie",
            "contact": "jamie@private.example",
            "message": "Private note for Russell only.",
            "is_private": True,
        },
    )
    assert r_priv.status_code == 200
    priv_id = r_priv.json()["id"]

    # 3. Bot fills hidden honeypot -> silently dropped without storing
    r_bot = client.post(
        "/api/messages",
        json={
            "name": "SpamBot",
            "message": "Buy crypto",
            "website": "http://spam.example",
        },
    )
    assert r_bot.status_code == 200
    assert len(store.list_all()) == 2

    # 4. Admin endpoints reject missing or wrong Bearer token
    assert client.get("/api/admin/messages").status_code == 401
    assert (
        client.get("/api/admin/messages", headers={"Authorization": "Bearer wrong"}).status_code
        == 403
    )

    headers = {"Authorization": "Bearer top-secret-token"}
    r_admin = client.get("/api/admin/messages", headers=headers)
    assert r_admin.status_code == 200
    admin_data = r_admin.json()
    assert admin_data["counts"]["pending"] == 2
    assert admin_data["counts"]["private"] == 1
    contacts = {m["name"]: m["contact"] for m in admin_data["messages"]}
    assert contacts["Alex"] == "alex@private.example"
    assert contacts["Jamie"] == "jamie@private.example"

    # 5. Approve Alex's note -> appears on public board WITHOUT leaking Alex's email!
    r_approve = client.post(
        f"/api/admin/messages/{pub_id}/status",
        headers=headers,
        json={"status": "approved"},
    )
    assert r_approve.status_code == 200

    # Even if Jamie's private note is marked approved, is_private=True keeps it off public board
    assert (
        client.post(
            f"/api/admin/messages/{priv_id}/status",
            headers=headers,
            json={"status": "approved"},
        ).status_code
        == 200
    )

    public_notes = client.get("/api/messages").json()["messages"]
    assert len(public_notes) == 1
    assert public_notes[0]["name"] == "Alex"
    assert "contact" not in public_notes[0]
    assert "alex@private.example" not in str(public_notes)

    # 6. Delete note works cleanly
    assert client.delete(f"/api/admin/messages/{pub_id}", headers=headers).status_code == 200
    assert client.get("/api/messages").json()["messages"] == []


def test_admin_endpoints_fail_closed_when_token_unset(tmp_path: Path):
    app = create_app(
        llm=CountingLLM(),
        message_store=FileMessageStore(tmp_path / "messages.json"),
        admin_token="",
    )
    client = TestClient(app)
    assert client.get("/api/admin/messages").status_code == 503
