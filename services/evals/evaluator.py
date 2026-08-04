from __future__ import annotations

from .config import EvalSettings
from .models import EvaluationRequest, EvaluationResult


class DeepEvalRunner:
    """Runs DeepEval judges through the LiteLLM Proxy, never a provider directly."""
    def __init__(self, settings: EvalSettings):
        self.settings = settings

    def evaluate(self, request: EvaluationRequest) -> EvaluationResult:
        # Imports stay local so service configuration and non-judge unit tests do not load heavy ML deps.
        from deepeval.metrics import ContextualPrecisionMetric, ContextualRecallMetric, FaithfulnessMetric
        from deepeval.models import LiteLLMModel
        from deepeval.test_case import LLMTestCase

        judge = LiteLLMModel(
            model=f"openai/{self.settings.eval_model}",
            api_key=self.settings.litellm_api_key,
            base_url=f"{self.settings.litellm_base_url.rstrip('/')}/v1",
            temperature=0,
        )
        test_case = LLMTestCase(input=request.question, actual_output=request.answer, expected_output=request.expected_output, retrieval_context=request.retrieval_context)
        faithfulness = FaithfulnessMetric(threshold=self.settings.faithfulness_threshold, model=judge, include_reason=True, async_mode=False)
        faithfulness.measure(test_case)
        precision_score = recall_score = None
        notes: list[str] = []
        if request.expected_output:
            precision = ContextualPrecisionMetric(model=judge, include_reason=True, async_mode=False)
            recall = ContextualRecallMetric(model=judge, include_reason=True, async_mode=False)
            precision.measure(test_case)
            recall.measure(test_case)
            precision_score, recall_score = float(precision.score), float(recall.score)
        else:
            notes.append("Context precision and recall require expected_output; evaluate this request after it is labelled.")
        return EvaluationResult(workspace_id=request.workspace_id, context_precision=precision_score, context_recall=recall_score, faithfulness=float(faithfulness.score), latency_ms=request.latency_ms, cost_usd=request.cost_usd, notes=notes)
