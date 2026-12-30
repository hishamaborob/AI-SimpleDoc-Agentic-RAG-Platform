from __future__ import annotations

from hashlib import sha256
from typing import Any, Protocol
from uuid import UUID

import requests


class HttpSession(Protocol):
    def get(self, *args: Any, **kwargs: Any) -> requests.Response: ...
    def put(self, *args: Any, **kwargs: Any) -> requests.Response: ...
    def post(self, *args: Any, **kwargs: Any) -> requests.Response: ...


def stable_point_id(workspace_id: str, document_id: str, chunk_index: int) -> str:
    """A deterministic UUID makes retries idempotent without leaking content."""
    digest = sha256(f"{workspace_id}:{document_id}:{chunk_index}".encode()).digest()[:16]
    return str(UUID(bytes=digest, version=4))


class LiteLLMEmbeddingsClient:
    def __init__(self, base_url: str, api_key: str, model: str, session: HttpSession | None = None):
        self.base_url, self.api_key, self.model = base_url.rstrip("/"), api_key, model
        self.session = session or requests.Session()

    def embed(self, inputs: list[str]) -> list[list[float]]:
        response = self.session.post(f"{self.base_url}/v1/embeddings", headers={"Authorization": f"Bearer {self.api_key}"}, json={"model": self.model, "input": inputs}, timeout=30)
        response.raise_for_status()
        data = response.json().get("data", [])
        vectors = [item["embedding"] for item in sorted(data, key=lambda item: item["index"])]
        if len(vectors) != len(inputs):
            raise ValueError("LiteLLM returned an unexpected number of embeddings")
        return vectors


class QdrantClient:
    def __init__(self, base_url: str, collection: str, session: HttpSession | None = None):
        self.base_url, self.collection = base_url.rstrip("/"), collection
        self.session = session or requests.Session()

    def ensure_collection(self, vector_size: int) -> None:
        existing = self.session.get(f"{self.base_url}/collections/{self.collection}", timeout=15)
        if existing.status_code == 200:
            return
        if existing.status_code != 404:
            existing.raise_for_status()
        response = self.session.put(f"{self.base_url}/collections/{self.collection}", json={"vectors": {"size": vector_size, "distance": "Cosine"}}, timeout=15)
        # A concurrent worker can create the collection after our GET; it is safe to continue.
        if response.status_code != 409:
            response.raise_for_status()

    def stored_created_at(self, *, workspace_id: str, document_id: str) -> str | None:
        """Event time of the stored version, or None if the document is not indexed. All its chunks share one value."""
        response = self.session.post(f"{self.base_url}/collections/{self.collection}/points/scroll", json={"filter": self._document_filter(workspace_id, document_id), "limit": 1, "with_payload": ["created_at"], "with_vector": False}, timeout=15)
        if response.status_code == 404:  # The collection is created on first ingest.
            return None
        response.raise_for_status()
        points = response.json()["result"]["points"]
        return points[0]["payload"].get("created_at") if points else None

    @staticmethod
    def _document_filter(workspace_id: str, document_id: str) -> dict[str, Any]:
        return {"must": [{"key": "tenant_id", "match": {"value": workspace_id}}, {"key": "document_id", "match": {"value": document_id}}]}

    def replace_document(self, *, workspace_id: str, document_id: str, points: list[dict[str, Any]]) -> None:
        # Scoping this delete by both fields prevents cross-workspace data removal.
        delete = self.session.post(f"{self.base_url}/collections/{self.collection}/points/delete", json={"filter": self._document_filter(workspace_id, document_id)}, timeout=15)
        delete.raise_for_status()
        upsert = self.session.put(f"{self.base_url}/collections/{self.collection}/points?wait=true", json={"points": points}, timeout=30)
        upsert.raise_for_status()
