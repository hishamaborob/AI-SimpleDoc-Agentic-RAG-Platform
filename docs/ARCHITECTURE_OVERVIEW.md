# SimpleDoc ARG Architecture Overview

## Purpose

The SimpleDoc Agentic RAG platform provides workspace-isolated search and analysis over generated SimpleDoc documents. It uses independently deployable Kubernetes services so document ingestion, AI access, search, evaluation, and frontend delivery can scale and fail independently.

## Trust boundaries

- The API Gateway accepts a trusted workspace identity and derives the tenant server-side.
- The Agent accepts that workspace context and applies it as a mandatory Qdrant filter in every retrieval and metadata operation.
- LiteLLM virtual keys restrict AI model access and budgets. All model, embedding, reranking, and evaluation-judge requests use this gateway.
- Kubernetes services obtain credentials from AWS Secrets Manager through External Secrets; credentials never live in source control or client browsers.

## Runtime flows

### Document ingestion

SimpleDoc emits completion/update events to SQS. The ingestion worker validates the event, chunks the content, requests embeddings from LiteLLM, and replaces only vectors matching that workspace and document in Qdrant.

### User question

The frontend calls the API Gateway with a server-issued workspace identity. The gateway invokes the Agent, which retrieves tenant-filtered Qdrant chunks, reranks them through LiteLLM, grades relevance, optionally retries once with a refined query, and returns a grounded answer plus sources as SSE.

### Quality and operations

The evaluation service can score a completed response. It routes DeepEval judges through LiteLLM, stores a short-lived workspace aggregate, and emits gateway traces and metrics through LiteLLM OTel v2 to the collector. Langfuse/Prometheus/Grafana provide durable observability; LiteLLM Aurora records key and spend data.

## Deployment components

- **AWS EKS:** runs LiteLLM, ingestion, Agent, API, and evaluation pods.
- **Aurora PostgreSQL:** LiteLLM virtual keys, teams, and spend records.
- **ElastiCache Redis:** LiteLLM caching and distributed rate limits.
- **SQS:** decoupled document-event delivery with retries and a DLQ.
- **Qdrant:** tenant-filtered vectors and document metadata.
- **OTel Collector / Langfuse:** traces and model metrics.

## Application architecture diagram

```mermaid
flowchart TB
    UI["SimpleDoc Frontend"] -->|"SSE: POST /v1/chat/stream\ntrusted workspace identity"| API["API Gateway\nservices/api"]
    API -->|"trusted workspace_id only"| AGENT["Agentic RAG Engine\nservices/agent + LangGraph"]
    AGENT -->|"chat, embeddings, rerank"| LLM["LiteLLM Proxy\nvirtual keys + budgets + guardrails"]
    AGENT -->|"mandatory tenant_id filter"| QDRANT[("Qdrant\ndocument vectors + metadata")]
    API -. "optional completed-response evaluation" .-> EVAL["Evaluations\nservices/evals + DeepEval"]
    EVAL -->|"judge requests"| LLM
    EVAL -->|"workspace aggregates"| EVAL

    SIMPLEDOC["SimpleDoc Events"] -->|"document.completed / updated"| SQS["AWS SQS + DLQ"]
    SQS --> INGEST["Ingestion Worker\nservices/ingestion"]
    INGEST -->|"embeddings"| LLM
    INGEST -->|"tenant-tagged upsert"| QDRANT

    LLM --> AURORA[("Aurora PostgreSQL\nkeys + spend logs")]
    LLM --> REDIS[("ElastiCache Redis\ncache + rate limits")]
    LLM -. "OTel v2 traces + GenAI metrics" .-> OTEL["OTel Collector"]
    OTEL --> LANGFUSE["Langfuse"]
    OTEL --> GRAFANA["Prometheus / Grafana"]

    SECRETS["AWS Secrets Manager\nvia External Secrets"] -. "runtime configuration" .-> LLM
    SECRETS -. "runtime configuration" .-> INGEST
    SECRETS -. "runtime configuration" .-> AGENT
    SECRETS -. "runtime configuration" .-> API
    SECRETS -. "runtime configuration" .-> EVAL
```
