from __future__ import annotations

from collections import defaultdict
from typing import Any

from .clients import LiteLLMClient, QdrantAgentClient


class VectorSearchTool:
    def __init__(self, llm: LiteLLMClient, vectors: QdrantAgentClient):
        self.llm, self.vectors = llm, vectors

    def run(self, workspace_id: str, query: str) -> list[dict[str, Any]]:
        return self.vectors.search(workspace_id=workspace_id, query_vector=self.llm.embed(query))


class DocumentFilterTool:
    def __init__(self, vectors: QdrantAgentClient):
        self.vectors = vectors

    def run(self, workspace_id: str, *, status: str | None = None, created_after: str | None = None) -> list[dict[str, Any]]:
        return self.vectors.filter_documents(workspace_id=workspace_id, status=status, created_after=created_after)


class TableAnalystTool:
    """Aggregates structured `tables` metadata after a tenant-scoped document query."""
    def __init__(self, document_filter: DocumentFilterTool):
        self.document_filter = document_filter

    def run(self, workspace_id: str, *, status: str | None = None, created_after: str | None = None) -> dict[str, float]:
        totals: defaultdict[str, float] = defaultdict(float)
        for point in self.document_filter.run(workspace_id, status=status, created_after=created_after):
            for table in point.get("payload", {}).get("tables", []):
                for row in table.get("rows", []):
                    label, amount = row.get("name"), row.get("total")
                    if label and isinstance(amount, (int, float)):
                        totals[str(label)] += float(amount)
        return dict(totals)
