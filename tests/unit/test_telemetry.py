from services.evals.models import EvaluationResult
from services.evals.telemetry import WorkspaceTelemetry


def result(workspace_id: str, faithfulness: float = 0.8, latency_ms: float = 120, cost_usd: float = 0.02) -> EvaluationResult:
    return EvaluationResult(workspace_id=workspace_id, context_precision=None, context_recall=None, faithfulness=faithfulness, latency_ms=latency_ms, cost_usd=cost_usd)


def test_workspace_metrics_are_aggregated_in_isolation():
    telemetry = WorkspaceTelemetry()
    telemetry.record(result("workspace-a", 0.8, 100, 0.02))
    telemetry.record(result("workspace-a", 0.6, 300, 0.03))
    telemetry.record(result("workspace-b", 1.0, 10, 0.50))
    summary = telemetry.summary("workspace-a")
    assert summary.query_count == 2
    assert summary.total_cost_usd == 0.05
    assert summary.average_latency_ms == 200
    assert summary.average_faithfulness == 0.7


def test_empty_workspace_has_no_telemetry():
    summary = WorkspaceTelemetry().summary("unknown")
    assert summary.query_count == 0
    assert summary.total_cost_usd == 0
