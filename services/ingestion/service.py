from __future__ import annotations

from typing import Any

from .chunking import chunk_text
from .clients import LiteLLMEmbeddingsClient, QdrantClient, stable_point_id
from .config import Settings
from .models import DocumentEvent


class IngestionService:
    def __init__(self, settings: Settings, embeddings: LiteLLMEmbeddingsClient, vectors: QdrantClient):
        self.settings, self.embeddings, self.vectors = settings, embeddings, vectors

    def ingest(self, event: DocumentEvent) -> int:
        chunks = chunk_text(event.content, size_words=self.settings.chunk_size_words, overlap_words=self.settings.chunk_overlap_words)
        vectors = self.embeddings.embed([chunk.text for chunk in chunks])
        if not vectors:
            return 0
        self.vectors.ensure_collection(len(vectors[0]))
        points: list[dict[str, Any]] = []
        for chunk, vector in zip(chunks, vectors, strict=True):
            points.append({"id": stable_point_id(event.workspace_id, event.document_id, chunk.index), "vector": vector, "payload": {"tenant_id": event.workspace_id, "document_id": event.document_id, "created_at": event.occurred_at, "status": event.document_status, "chunk_index": chunk.index, "text": chunk.text}})
        self.vectors.replace_document(workspace_id=event.workspace_id, document_id=event.document_id, points=points)
        return len(points)
