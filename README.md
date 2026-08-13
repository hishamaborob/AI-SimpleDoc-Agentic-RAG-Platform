# SimpleDoc Agentic RAG Platform

This repository contains the foundation for a production-oriented, multi-tenant system that lets SimpleDoc users search and analyse their generated documents with AI.

It is designed as a set of small services running on AWS EKS. Every AI request goes through a central LiteLLM gateway, and every document lookup is restricted to the user's SimpleDoc workspace.

## What it does

1. SimpleDoc sends a document event when a document is completed or updated.
2. The ingestion worker splits the document into small sections, generates embeddings through LiteLLM, and stores the sections in Qdrant.
3. The agent service searches only the requesting workspace's document sections, reranks them, checks whether they are relevant, and writes an answer grounded in that context.
4. If the first retrieval appears irrelevant, the agent improves the search query and retries once.

```text
SimpleDoc event → SQS → Ingestion worker → LiteLLM embeddings → Qdrant
                                                              ↓
SimpleDoc frontend → API layer (Phase 5) → Agent → LiteLLM chat/rerank
                                              ↓
                                      Tenant-scoped Qdrant search
```

## Project status

| Phase | Scope | Status |
| --- | --- | --- |
| 1 | LiteLLM gateway infrastructure, virtual keys, Aurora/Redis configuration | Implemented |
| 2 | Event-driven document ingestion and tenant-tagged Qdrant vectors | Implemented |
| 3 | LangGraph agentic RAG service with reranking and correction | Implemented |
| 4 | Live evaluations and telemetry | Implemented |
| 5 | Frontend API, end-to-end tests, and final developer documentation | Implemented |

## Key design rules

- **One AI gateway:** services call LiteLLM's OpenAI-compatible API, never a provider directly.
- **Workspace isolation:** vectors include `tenant_id`, and all search/delete/metadata operations filter it with the workspace ID.
- **Least privilege:** LiteLLM virtual keys limit accessible models and spending; Kubernetes workloads use separate identities and runtime secrets.
- **No secrets in Git:** values such as database URLs, model-provider keys, and LiteLLM keys are injected from AWS Secrets Manager through External Secrets.
- **Safe retries:** ingestion uses deterministic vector IDs and acknowledges an SQS message only after a successful write.

## Repository map

| Path | Purpose |
| --- | --- |
| `.env.example` | Local configuration template; contains placeholders only |
| `Init-Prompt.md` | Original project scope and phased delivery requirements |
| `helm/` | LiteLLM Helm values for the EKS deployment |
| `k8s/litellm/` | LiteLLM namespace, config, secret sync, service identity, and network policy |
| `k8s/ingestion/` | Ingestion worker deployment and runtime-secret configuration |
| `k8s/agent/` | Agent deployment, internal service, and runtime-secret configuration |
| `k8s/evals/` | Evaluation service deployment and runtime-secret configuration |
| `k8s/api/` | Frontend API Gateway deployment and runtime-secret configuration |
| `observability/` | OpenTelemetry Collector configuration and Grafana dashboard starter |
| `scripts/` | Operational scripts, including LiteLLM workspace-key provisioning |
| `services/ingestion/` | SQS worker that chunks documents, embeds them, and writes tenant-tagged Qdrant points |
| `services/agent/` | Internal FastAPI/LangGraph RAG engine, tools, and LiteLLM/Qdrant clients |
| `services/evals/` | Live DeepEval scoring and workspace-level latency/cost/faithfulness summaries |
| `services/api/` | Authenticated server-sent-event endpoint for SimpleDoc frontends |
| `tests/unit/` | Isolated tests for provisioning, ingestion, and telemetry behaviour |
| `tests/integration/` | LangGraph workflow integration tests using deterministic fakes |
| `tests/e2e/` | API-level workspace-isolation and prompt-injection security tests |
| `docs/` | Phase guides and the complete architecture overview |

## Prerequisites

For local development, install Python 3.10+ and the project dependencies:

```bash
python3 -m pip install -r requirements-dev.txt \
  -r services/ingestion/requirements.txt \
  -r services/agent/requirements.txt \
  -r services/evals/requirements.txt \
  -r services/api/requirements.txt
```

For EKS deployment, the cluster needs:

- AWS EKS with IRSA enabled
- AWS Aurora PostgreSQL and ElastiCache Redis for LiteLLM
- AWS SQS with a dead-letter queue for document events
- Qdrant reachable only by authorized services
- External Secrets Operator connected to AWS Secrets Manager

See [Phase 1](docs/PHASE_1_GATEWAY_INFRA.md), [Phase 2](docs/PHASE_2_INGESTION.md), [Phase 3](docs/PHASE_3_ARG_ENGINE.md), [Phase 4](docs/PHASE_4_EVALS_TELEMETRY.md), and [Phase 5](docs/PHASE_5_API_E2E.md) for configuration details.

## Run locally

Copy the environment template and set real development values. Do not commit the resulting `.env` file.

```bash
cp .env.example .env
```

The internal agent service expects `LITELLM_BASE_URL`, `LITELLM_API_KEY`, and `QDRANT_URL`. Start it with:

```bash
uvicorn services.agent.app:app --host 0.0.0.0 --port 8080
```

Example internal request:

```bash
curl http://localhost:8080/v1/agent/query \
  -H 'Content-Type: application/json' \
  -d '{"workspace_id":"workspace-123","question":"What are the payment terms?"}'
```

The agent endpoint remains internal. The API Gateway is the frontend entry point and binds workspace identity before calling the agent. Do not expose the Agent, Qdrant, LiteLLM, or evaluation service directly to browsers.

## Run tests

```bash
python3 -m pytest -q
```

The tests cover LiteLLM virtual-key provisioning, document chunking, required tenant metadata, safe SQS acknowledgement, Qdrant tenant filters, workspace telemetry, the agent's one-time correction flow, and API prompt-injection tenant isolation.

## Deploy to EKS

Deployment manifests intentionally contain placeholders such as `<registry>`, `<tag>`, and `<account-id>`. Replace them through your deployment pipeline, configure the referenced AWS Secrets Manager entries, and apply the relevant manifests.

```bash
kubectl apply -k k8s/litellm
kubectl apply -k k8s/ingestion
kubectl apply -k k8s/agent
kubectl apply -k k8s/evals
kubectl apply -k k8s/api
```

LiteLLM itself is deployed using the upstream Helm chart and [the provided values file](helm/litellm-values.yaml). The phase documentation includes the exact command and required secret fields. 

## Documentation

- [Phase 1 — Gateway infrastructure](docs/PHASE_1_GATEWAY_INFRA.md)
- [Phase 2 — Ingestion pipeline](docs/PHASE_2_INGESTION.md)
- [Phase 3 — Agentic RAG engine](docs/PHASE_3_ARG_ENGINE.md)
- [Phase 4 — Evaluations and telemetry](docs/PHASE_4_EVALS_TELEMETRY.md)
- [Phase 5 — Streaming API and E2E security](docs/PHASE_5_API_E2E.md)
- [Architecture overview](docs/ARCHITECTURE_OVERVIEW.md)

## Important limitation

The platform foundation is complete through Phase 5. Before production launch, replace deployment placeholders, provision approved AWS resources and secrets, validate model-provider configurations, and run the full test suite in a dedicated integration environment.
