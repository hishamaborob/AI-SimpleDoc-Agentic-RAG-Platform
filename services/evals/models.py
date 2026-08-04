from __future__ import annotations

from pydantic import BaseModel, Field


class EvaluationRequest(BaseModel):
    workspace_id: str = Field(min_length=1, max_length=128)
    question: str = Field(min_length=1)
    answer: str = Field(min_length=1)
    retrieval_context: list[str] = Field(min_length=1)
    expected_output: str | None = None
    latency_ms: float = Field(ge=0)
    cost_usd: float = Field(ge=0)


class EvaluationResult(BaseModel):
    workspace_id: str
    context_precision: float | None
    context_recall: float | None
    faithfulness: float
    latency_ms: float
    cost_usd: float
    notes: list[str] = []


class WorkspaceSummary(BaseModel):
    workspace_id: str
    query_count: int
    total_cost_usd: float
    average_latency_ms: float
    average_faithfulness: float
