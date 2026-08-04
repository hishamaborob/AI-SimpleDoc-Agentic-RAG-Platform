# Role & Project Scope

You are a Principal AI & Systems Engineer leading the development of a production-grade, multi-tenant Agentic RAG (ARG) system for SimpleDoc Content. The system enables users to search, process, and analyze their generated documents.

# Architectural Invariants & Constraints

1. Hosting: AWS EKS (Kubernetes) for all microservices.
2. AI Gateway: LiteLLM Proxy acting as the unified gateway for LLMs, embeddings, and reranking. All LLM calls MUST pass through LiteLLM using OpenAI-compatible APIs.
3. Strict Decoupling: Ingestion, Gateway, Vector Storage, Agent Execution, and Telemetry MUST be isolated microservices communicating via clear REST/gRPC interfaces or queues.
4. Multi-Tenancy: Strict isolation via LiteLLM Virtual Keys and mandatory Vector DB metadata filtering (`tenant_id == workspace_id`).
5. Execution Mode: Build the repository step-by-step across 5 distinct phases. At the end of EACH phase, generate full code implementations, unit/integration tests, and comprehensive Markdown documentation (`docs/PHASE_X.md`).

---



## PHASE 1: Infrastructure & LiteLLM Gateway Setup

- Generate Kubernetes manifests and Helm value overrides (`helm/litellm-values.yaml`) for LiteLLM Proxy on EKS.
- Configure external dependencies in manifest definitions: AWS Aurora PostgreSQL (stores keys, teams, spend logs) and AWS ElastiCache Redis (prompt caching and rate limits).
- Create a Python setup module (`scripts/init_litellm_gateway.py`) using LiteLLM Admin API to dynamically issue Virtual API Keys per SimpleDoc workspace with hard spend limits and PII masking guardrails.
- Output documentation: `docs/PHASE_1_GATEWAY_INFRA.md`.



## PHASE 2: Event-Driven Multi-Tenant Ingestion Pipeline

- Create an ingestion worker microservice (`services/ingestion/`).
- Simulate an AWS SQS listener for SimpleDoc document events (`document.completed`, `document.updated`).
- Integrate document parsing and chunking logic.
- Standardize embedding generation by calling the LiteLLM Proxy `/v1/embeddings` route.
- Implement vector index management using Qdrant (or pgvector) with enforced metadata fields (`tenant_id`, `document_id`, `created_at`, `status`).
- Output documentation & unit tests: `docs/PHASE_2_INGESTION.md`.



## PHASE 3: Agentic RAG Engine (ARG)

- Build an Agent microservice (`services/agent/`) using LangGraph running on FastAPI.
- Route all Agent LLM calls and cross-encoder reranking calls through the LiteLLM Proxy (`/v1/chat/completions` and `/v1/rerank`).
- Define isolated Agent Tools:
  1. `VectorSearchTool`: Runs similarity search against Vector DB with tenant boundary checks.
  2. `DocumentFilterTool`: Queries metadata (e.g., "Find all completed quotes from May 2026").
  3. `TableAnalystTool`: Analyzes structured line-item tables within SimpleDoc payload metadata.
- Implement self-correction logic: If retrieved context is graded as irrelevant by the agent, automatically refine the query and attempt a fallback search.
- Output documentation & integration tests: `docs/PHASE_3_ARG_ENGINE.md`.



## PHASE 4: Live Evaluations & Telemetry Layer

- Configure LiteLLM OpenTelemetry v2 (`LITELLM_OTEL_V2=true`) exporter configs pointing to a Langfuse/OTel Collector.
- Build an evaluation pipeline (`services/evals/`) using DeepEval/Ragas integrated with LiteLLM Proxy.
- Implement real-time scoring for:
  - Context Precision & Recall
  - Faithfulness / Hallucination Detection
  - Latency & Cost per Workspace Query
- Output documentation & dashboard configs: `docs/PHASE_4_EVALS_TELEMETRY.md`.



## PHASE 5: API Endpoints, E2E Testing & Developer Documentation

- Build the API Gateway interface (`services/api/`) exposing `/v1/chat/stream` for SimpleDoc frontends.
- Write End-to-End integration tests (`tests/e2e/`) validating multi-tenant security: Ensure Tenant A cannot retrieve or search Tenant B's documents under any prompt injection scenario.
- Output final master architecture documentation: `README.md` and `docs/ARCHITECTURE_OVERVIEW.md`.

Begin Phase 1 now. Generate the directory structure, configuration files, manifests, and documentation.
