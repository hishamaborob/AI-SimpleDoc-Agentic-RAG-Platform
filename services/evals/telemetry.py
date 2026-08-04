from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from .models import EvaluationResult, WorkspaceSummary


@dataclass
class _Totals:
    count: int = 0
    cost: float = 0
    latency: float = 0
    faithfulness: float = 0


class WorkspaceTelemetry:
    """Small in-process aggregate; export raw spans/metrics through OTel for production retention."""
    def __init__(self):
        self._totals: dict[str, _Totals] = defaultdict(_Totals)

    def record(self, result: EvaluationResult) -> None:
        total = self._totals[result.workspace_id]
        total.count += 1
        total.cost += result.cost_usd
        total.latency += result.latency_ms
        total.faithfulness += result.faithfulness

    def summary(self, workspace_id: str) -> WorkspaceSummary:
        total = self._totals[workspace_id]
        if not total.count:
            return WorkspaceSummary(workspace_id=workspace_id, query_count=0, total_cost_usd=0, average_latency_ms=0, average_faithfulness=0)
        return WorkspaceSummary(workspace_id=workspace_id, query_count=total.count, total_cost_usd=round(total.cost, 6), average_latency_ms=total.latency / total.count, average_faithfulness=total.faithfulness / total.count)
