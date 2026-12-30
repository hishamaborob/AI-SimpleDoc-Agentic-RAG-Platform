from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException

from .config import EvalSettings
from .evaluator import DeepEvalRunner
from .models import EvaluationRequest, EvaluationResult, WorkspaceSummary
from .telemetry import WorkspaceTelemetry

LOG = logging.getLogger(__name__)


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
            # Judge errors can quote document text, so log only the type.
            LOG.error("evaluation failed for workspace %s: %s", request.workspace_id, type(exc).__name__)
            raise HTTPException(status_code=502, detail="Evaluation failed") from exc
        telemetry.record(result)
        return result

    @app.get("/v1/workspaces/{workspace_id}/telemetry", response_model=WorkspaceSummary)
    def workspace_telemetry(workspace_id: str) -> WorkspaceSummary:
        return telemetry.summary(workspace_id)

    return app
