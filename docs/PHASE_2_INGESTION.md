# Phase 2 — Event-Driven Multi-Tenant Ingestion

## Outcome

`services/ingestion` consumes `document.completed` and `document.updated` messages from SQS, chunks document text, obtains embeddings exclusively through LiteLLM's OpenAI-compatible `/v1/embeddings` endpoint, and writes vectors to Qdrant.

Every point includes the required `tenant_id`, `document_id`, `created_at`, and `status` fields. The tenant is copied from the trusted event workspace identifier. Document replacement deletes with both `tenant_id` and `document_id`, so a retry or update cannot delete another workspace's vectors.

## Event contract

```json
{
  "event_type": "document.completed",
  "workspace_id": "workspace-123",
  "occurred_at": "2026-08-02T12:00:00Z",
  "document": {
    "id": "doc-456",
    "status": "completed",
    "content": "Extracted SimpleDoc text"
  }
}
```

An event whose `occurred_at` is older than the stored version of the document is acknowledged and skipped, so late delivery cannot overwrite newer content. `occurred_at` must be ISO 8601; if omitted, the processing time is used and ordering cannot be protected. The check is not atomic, so two workers handling the same document at the same moment can still race.

Invalid payloads and downstream failures are not acknowledged. SQS retries them and later moves them to its configured dead-letter queue.

## Configuration and deployment

The `ingestion-runtime` secret supplies `LITELLM_BASE_URL`, `LITELLM_API_KEY`, `QDRANT_URL`, and `SQS_QUEUE_URL`. Issue a LiteLLM virtual key for the ingestion workload that permits only `simpledoc-embedding`. `workspace_id` remains mandatory data-plane metadata, and all future searches must filter by it.

Optional settings are `QDRANT_COLLECTION`, `EMBEDDING_MODEL`, `AWS_REGION`, `CHUNK_SIZE_WORDS` (350), and `CHUNK_OVERLAP_WORDS` (50).

```bash
docker build -f services/ingestion/Dockerfile -t <registry>/simpledoc-ingestion:<tag> .
kubectl apply -k k8s/ingestion
```

Configure an SQS dead-letter queue and a visibility timeout greater than the worst-case embedding plus Qdrant-write duration. The worker IRSA role needs only `sqs:ReceiveMessage`, `sqs:DeleteMessage`, and `sqs:GetQueueAttributes` on its queue and DLQ.

## Tests

```bash
python3 -m pip install -r requirements-dev.txt -r services/ingestion/requirements.txt
python3 -m pytest -q tests/unit/test_ingestion.py
```

The test suite verifies event validation, overlapping chunks, required tenant metadata, and acknowledgement only after successful ingestion. Before production, add an integration environment using LocalStack SQS, a disposable Qdrant collection, and LiteLLM; assert that an update in tenant A cannot remove or retrieve a tenant B point.

## Operations

- Qdrant must be reachable only from authorized in-cluster services; its query API does not replace application-side tenant filters.
- Do not log document contents or API keys. The worker logs only IDs and chunk counts.
- Monitor SQS age of oldest message, DLQ depth, LiteLLM embedding latency/errors, and Qdrant write failures.
