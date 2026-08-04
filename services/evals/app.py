from __future__ import annotations

from fastapi import FastAPI, HTTPException

from .config import EvalSettings
from .evaluator import DeepEvalRunner
from .models import EvaluationRequest, EvaluationResult, WorkspaceSummary
from .telemetry import WorkspaceTelemetry


def create_app(settings: EvalSettings | None = None, runner: DeepEvalRunner | None = None) -> FastAPI:
    settings = settings or EvalSettings.from_env()
    runner, telemetry = runner or DeepEvalRunner(settings), WorkspaceTelemetry()
    app = FastAPI(title="SimpleDoc ARG Evaluations", version="0.1.0")

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/v1/evaluations", response_model=EvaluationResult)
    def evaluate(request: EvaluationRequest) -> EvaluationResult:
        try:
            result = runner.evaluate(request)
        except Exception as exc:
            raise HTTPException(status_code=502, detail="Evaluation failed") from exc
        telemetry.record(result)
        return result

    @app.get("/v1/workspaces/{workspace_id}/telemetry", response_model=WorkspaceSummary)
    def workspace_telemetry(workspace_id: str) -> WorkspaceSummary:
        return telemetry.summary(workspace_id)

    return app


app = create_app()
