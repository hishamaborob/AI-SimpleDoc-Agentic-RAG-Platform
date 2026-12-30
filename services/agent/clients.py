from __future__ import annotations

import json
from typing import Any, Protocol

import requests


class HttpSession(Protocol):
    def post(self, *args: Any, **kwargs: Any) -> requests.Response: ...


class LiteLLMClient:
    def __init__(self, base_url: str, api_key: str, chat_model: str, rerank_model: str, session: HttpSession | None = None):
        self.base_url, self.api_key = base_url.rstrip("/"), api_key
        self.chat_model, self.rerank_model = chat_model, rerank_model
        self.session = session or requests.Session()

    def chat(self, *, system: str, user: str) -> str:
        response = self.session.post(f"{self.base_url}/v1/chat/completions", headers={"Authorization": f"Bearer {self.api_key}"}, json={"model": self.chat_model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}], "temperature": 0}, timeout=45)
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]

    def embed(self, text: str) -> list[float]:
        response = self.session.post(f"{self.base_url}/v1/embeddings", headers={"Authorization": f"Bearer {self.api_key}"}, json={"model": "simpledoc-embedding", "input": text}, timeout=30)
        response.raise_for_status()
        return response.json()["data"][0]["embedding"]

    def rerank(self, query: str, documents: list[str]) -> list[tuple[int, float]]:
        response = self.session.post(f"{self.base_url}/v1/rerank", headers={"Authorization": f"Bearer {self.api_key}"}, json={"model": self.rerank_model, "query": query, "documents": documents}, timeout=30)
        response.raise_for_status()
        results = response.json().get("results", [])
        return [(int(item["index"]), float(item.get("relevance_score", item.get("score", 0)))) for item in results]

    def json_decision(self, *, system: str, user: str) -> dict[str, Any]:
        content = self.chat(system=system, user=user)
        try:
            # Models often wrap JSON in a Markdown fence or a short preamble.
            return json.loads(content[content.find("{") : content.rfind("}") + 1])
        except json.JSONDecodeError as exc:
            raise ValueError("LiteLLM grader returned non-JSON content") from exc


class QdrantAgentClient:
    def __init__(self, base_url: str, collection: str, session: HttpSession | None = None):
        self.base_url, self.collection, self.session = base_url.rstrip("/"), collection, session or requests.Session()

    @staticmethod
    def _tenant_filter(workspace_id: str, extra: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        return {"must": [{"key": "tenant_id", "match": {"value": workspace_id}}, *(extra or [])]}

    def search(self, *, workspace_id: str, query_vector: list[float], limit: int = 12) -> list[dict[str, Any]]:
        response = self.session.post(f"{self.base_url}/collections/{self.collection}/points/query", json={"query": query_vector, "filter": self._tenant_filter(workspace_id), "limit": limit, "with_payload": True}, timeout=30)
        response.raise_for_status()
        return response.json().get("result", {}).get("points", [])

    def filter_documents(self, *, workspace_id: str, status: str | None = None, created_after: str | None = None) -> list[dict[str, Any]]:
        extra: list[dict[str, Any]] = []
        if status:
            extra.append({"key": "status", "match": {"value": status}})
        if created_after:
            extra.append({"key": "created_at", "range": {"gte": created_after}})
        response = self.session.post(f"{self.base_url}/collections/{self.collection}/points/scroll", json={"filter": self._tenant_filter(workspace_id, extra), "limit": 100, "with_payload": True, "with_vector": False}, timeout=30)
        response.raise_for_status()
        return response.json().get("result", {}).get("points", [])
