from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

SUPPORTED_EVENT_TYPES = frozenset({"document.completed", "document.updated"})


@dataclass(frozen=True)
class DocumentEvent:
    event_type: str
    workspace_id: str
    document_id: str
    content: str
    occurred_at: str
    document_status: str

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> "DocumentEvent":
        document = payload.get("document") or {}
        event_type = str(payload.get("event_type", ""))
        workspace_id = str(payload.get("workspace_id", ""))
        document_id = str(document.get("id", payload.get("document_id", "")))
        content = str(document.get("content", ""))
        if event_type not in SUPPORTED_EVENT_TYPES:
            raise ValueError(f"Unsupported event_type: {event_type}")
        if not workspace_id or not document_id or not content.strip():
            raise ValueError("workspace_id, document id, and document content are required")
        return cls(event_type, workspace_id, document_id, content, str(payload.get("occurred_at") or datetime.now(timezone.utc).isoformat()), str(document.get("status", "completed")))


@dataclass(frozen=True)
class Chunk:
    index: int
    text: str
