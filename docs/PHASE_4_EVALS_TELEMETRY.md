# Phase 4 — Live Evaluations and Telemetry

## Outcome

Phase 4 adds two complementary signals:

1. **Gateway observability:** LiteLLM OTel v2 sends traces and GenAI metrics to an in-cluster OpenTelemetry Collector, which can forward traces to Langfuse and metrics to Prometheus/Grafana.
2. **RAG quality evaluation:** `services/evals` accepts a completed query, calls DeepEval judges through the LiteLLM Proxy, and records workspace-level latency, cost, and faithfulness summaries.

The evaluation service never uses a model-provider SDK. `DeepEvalRunner` creates DeepEval's `LiteLLMModel` with the LiteLLM Proxy as `base_url`, so judge traffic has the same access controls, spend accounting, PII guardrails, and telemetry as the application.

## Metrics

| Metric | Meaning | Requirement |
| --- | --- | --- |
| Context precision | Retrieved context is focused and ranked usefully | `expected_output` |
| Context recall | Retrieved context contains information required for the ideal answer | `expected_output` |
| Faithfulness | Answer claims are supported by retrieved context | Question, answer, retrieved context |
| Latency | Request duration supplied from the traced query | `latency_ms` |
| Cost | LiteLLM-recorded request cost supplied by the caller | `cost_usd` |

Precision and recall are intentionally returned as `null` when there is no labelled expected answer. Fabricating these reference-based scores in production would be misleading. Capture labelled feedback or a curated golden set, then post it to the service for a complete score. Faithfulness remains available for live, referenceless monitoring.

## API

`POST /v1/evaluations`

```json
{
  "workspace_id": "workspace-123",
  "question": "What are the payment terms?",
  "answer": "Payment is due within 30 days.",
  "retrieval_context": ["Invoices are due within 30 days of receipt."],
  "expected_output": "Payment is due within 30 days of receipt.",
  "latency_ms": 842.3,
  "cost_usd": 0.0031
}
```

`GET /v1/workspaces/{workspace_id}/telemetry` returns the current process-local query count, aggregate cost, average latency, and average faithfulness. This endpoint is an operational convenience; durable history belongs in the OTel/Langfuse backend and LiteLLM's spend database.

## OTel and Langfuse setup

`helm/litellm-values.yaml` enables `LITELLM_OTEL_V2=true`, GenAI metrics, and OTLP/HTTP export to `otel-collector.simpledoc-observability.svc.cluster.local:4318`.

Deploy an OpenTelemetry Collector with [observability/otel-collector-config.yaml](../observability/otel-collector-config.yaml). It expects these runtime-only environment values:

- `LANGFUSE_OTLP_ENDPOINT` — Langfuse's OTLP trace ingestion endpoint.
- `LANGFUSE_OTLP_AUTHORIZATION` — the required Langfuse authorization value.

The collector exposes Prometheus metrics on port `8889`. Import [arg-overview-dashboard.json](../observability/grafana/arg-overview-dashboard.json) into Grafana after confirming your collector's emitted GenAI metric names; names can differ across collector and semantic-convention versions.

Do not send raw document text, prompts, or answers to a telemetry backend until retention, access control, and data-processing agreements are approved. Use OTel processors to redact sensitive attributes before export.

## Deploy and test

```bash
python3 -m pip install -r requirements-dev.txt -r services/evals/requirements.txt
docker build -f services/evals/Dockerfile -t <registry>/simpledoc-evals:<tag> .
kubectl apply -k k8s/evals
python3 -m pytest -q tests/unit/test_telemetry.py
```

Before production rollout, verify a traced LiteLLM request appears in Langfuse, validate that OTel has no raw document content, compare submitted `cost_usd` with LiteLLM spend logs, and establish alerts for low faithfulness, high p95 latency, and unexpected workspace spend.

## References

- [LiteLLM OTel v2 documentation](https://docs.litellm.ai/docs/observability/opentelemetry_v2)
- [DeepEval LiteLLM integration](https://deepeval.com/integrations/models/litellm)
- [DeepEval faithfulness metric](https://deepeval.com/docs/metrics-faithfulness)
- [DeepEval contextual recall metric](https://deepeval.com/docs/metrics-contextual-recall)
