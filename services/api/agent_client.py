from __future__ import annotations

from typing import Any, Protocol

import requests


class HttpSession(Protocol):
    def post(self, *args: Any, **kwargs: Any) -> requests.Response: ...


class AgentClient:
    def __init__(self, base_url: str, session: HttpSession | None = None):
        self.base_url, self.session = base_url.rstrip("/"), session or requests.Session()

    def query(self, workspace_id: str, question: str) -> dict[str, Any]:
        response = self.session.post(f"{self.base_url}/v1/agent/query", json={"workspace_id": workspace_id, "question": question}, timeout=90)
        response.raise_for_status()
        return response.json()
