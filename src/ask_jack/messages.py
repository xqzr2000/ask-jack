"""Moderated public message board / guestbook store for Ask Jack.

Uses a clean MessageStore protocol so Codespaces/local runs persist to an atomic JSON
file (data/messages.json, gitignored) while Milestone 2 Cloud Run deployment can swap
in a Firestore-backed store without changing routes or UI.

Privacy & moderation rules:
- Every new message starts as status='pending' (approve-before-publish).
- Optional visitor contact info (email/handle) is NEVER returned by public reads.
- Visitors may also tick is_private=True to send a private note only Russell can read.
"""

from __future__ import annotations

import json
import os
import threading
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, Protocol

MessageStatus = Literal["pending", "approved", "hidden"]
VALID_STATUSES: frozenset[str] = frozenset({"pending", "approved", "hidden"})

DEFAULT_MESSAGES_PATH = Path(__file__).resolve().parents[2] / "data" / "messages.json"


@dataclass(frozen=True)
class BoardMessage:
    id: str
    name: str
    message: str
    contact: str
    is_private: bool
    status: MessageStatus
    created_at: str

    def to_public_dict(self) -> dict[str, str]:
        """Public representation: strips private reply contact and moderation metadata."""
        return {
            "id": self.id,
            "name": self.name,
            "message": self.message,
            "created_at": self.created_at,
        }

    def to_admin_dict(self) -> dict[str, Any]:
        """Owner moderation representation: includes private reply contact and status."""
        return {
            "id": self.id,
            "name": self.name,
            "message": self.message,
            "contact": self.contact,
            "is_private": self.is_private,
            "status": self.status,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> BoardMessage:
        status = str(raw.get("status") or "pending")
        if status not in VALID_STATUSES:
            status = "pending"
        return cls(
            id=str(raw["id"]),
            name=str(raw["name"]),
            message=str(raw["message"]),
            contact=str(raw.get("contact") or ""),
            is_private=bool(raw.get("is_private", False)),
            status=status,  # type: ignore[arg-type]
            created_at=str(raw["created_at"]),
        )


class MessageStore(Protocol):
    def add(
        self,
        *,
        name: str,
        message: str,
        contact: str = "",
        is_private: bool = False,
    ) -> BoardMessage: ...

    def list_public(self, *, limit: int = 50) -> list[BoardMessage]: ...

    def list_all(self, *, status: str | None = None) -> list[BoardMessage]: ...

    def set_status(self, message_id: str, status: MessageStatus) -> BoardMessage | None: ...

    def delete(self, message_id: str) -> bool: ...


class FileMessageStore:
    """Thread-safe atomic JSON file store for Codespaces and local testing."""

    def __init__(self, path: Path | None = None) -> None:
        env_path = os.getenv("ASK_JACK_MESSAGES_FILE", "").strip()
        self.path = (path or (Path(env_path) if env_path else DEFAULT_MESSAGES_PATH)).resolve()
        self._lock = threading.Lock()
        self._messages: list[BoardMessage] = self._load_from_disk()

    def _load_from_disk(self) -> list[BoardMessage]:
        if not self.path.is_file():
            return []
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        if not isinstance(raw, list):
            return []
        out: list[BoardMessage] = []
        for item in raw:
            if isinstance(item, dict) and {"id", "name", "message", "created_at"} <= item.keys():
                out.append(BoardMessage.from_dict(item))
        return out

    def _save_to_disk(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.tmp")
        payload = [m.to_admin_dict() for m in self._messages]
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.path)

    def add(
        self,
        *,
        name: str,
        message: str,
        contact: str = "",
        is_private: bool = False,
    ) -> BoardMessage:
        entry = BoardMessage(
            id=uuid.uuid4().hex[:12],
            name=name.strip(),
            message=message.strip(),
            contact=contact.strip(),
            is_private=bool(is_private),
            status="pending",
            created_at=datetime.now(UTC).isoformat(timespec="seconds"),
        )
        with self._lock:
            self._messages.insert(0, entry)
            self._save_to_disk()
        return entry

    def list_public(self, *, limit: int = 50) -> list[BoardMessage]:
        with self._lock:
            approved = [
                m for m in self._messages if m.status == "approved" and not m.is_private
            ]
            return approved[:limit]

    def list_all(self, *, status: str | None = None) -> list[BoardMessage]:
        with self._lock:
            if status and status in VALID_STATUSES:
                return [m for m in self._messages if m.status == status]
            return list(self._messages)

    def set_status(self, message_id: str, status: MessageStatus) -> BoardMessage | None:
        if status not in VALID_STATUSES:
            raise ValueError(f"Unsupported status: {status!r}")
        with self._lock:
            for idx, item in enumerate(self._messages):
                if item.id == message_id:
                    updated = BoardMessage(
                        id=item.id,
                        name=item.name,
                        message=item.message,
                        contact=item.contact,
                        is_private=item.is_private,
                        status=status,
                        created_at=item.created_at,
                    )
                    self._messages[idx] = updated
                    self._save_to_disk()
                    return updated
        return None

    def delete(self, message_id: str) -> bool:
        with self._lock:
            before = len(self._messages)
            self._messages = [m for m in self._messages if m.id != message_id]
            if len(self._messages) != before:
                self._save_to_disk()
                return True
        return False
