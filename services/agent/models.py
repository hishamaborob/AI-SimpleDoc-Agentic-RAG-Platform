from __future__ import annotations

from typing import Any, TypedDict

from pydantic import BaseModel, Field


class AgentQuery(BaseModel):
    workspace_id: str = Field(min_length=1, max_length=128)
    question: str = Field(min_length=1, max_length=8_000)


class Source(BaseModel):
    document_id: str
    chunk_index: int
    text: str
    score: float | None = None


class AgentResponse(BaseModel):
    answer: str
    sources: list[Source]
    corrected_query: bool


class AgentState(TypedDict, total=False):
    workspace_id: str
    question: str
    search_query: str
    contexts: list[dict[str, Any]]
    relevant: bool
    correction_attempt: int
    answer: str
