# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

SimpleDoc ARG ("Agentic RAG"): a multi-tenant document Q&A platform made of small Python services deployed to AWS EKS. "Workspace" and "tenant" are the same thing: `workspace_id` in code and APIs, `tenant_id` in Qdrant payloads.

## Commands

Install (Python 3.10+; the service images use 3.12). Each service has its own `requirements.txt`; there is no lockfile or package metadata.

```bash
python3 -m venv .venv
source .venv/bin/activate   # repeat in each new terminal
python3 -m pip install -r requirements-dev.txt \
  -r services/ingestion/requirements.txt -r services/agent/requirements.txt \
  -r services/evals/requirements.txt -r services/api/requirements.txt
```

Test, from the repo root (`python3 -m pytest` puts the root on `sys.path`, which the `services.*` and `scripts.*` imports need):

```bash
# All tests
make test   # python3 -m pytest -q

# Single test
python3 -m pytest -q tests/unit/test_ingestion.py::test_incomplete_event_is_rejected
```

Tests need no environment variables or live services. If pytest crashes at startup with a `sentry_sdk` error, reinstall `services/evals/requirements.txt`: it pins `sentry-sdk<3` because DeepEval 3.x (which auto-registers a pytest plugin) cannot be imported with version 3.

Run a service (no code loads `.env`; pass it explicitly):

```bash
uvicorn --factory services.agent.app:create_app --env-file .env --host 0.0.0.0 --port 8080   # likewise services.api, services.evals
set -a; source .env; set +a; python3 -m services.ingestion.worker
```

Local end-to-end stack (Docker; no AWS or model API key needed):

```bash
make local-up                 # LiteLLM :4000, Qdrant :6333, Postgres, fake model provider
make run-agent                # :8080, separate terminal
make run-api                  # :8000, separate terminal
make local-ingest             # bypasses SQS; WORKSPACE= and FILE= override the defaults
make local-ask Q="What are the payment terms?"
make local-down               # local-reset also deletes the data
```

`local/litellm-config.yaml` mirrors the aliases and masking in `k8s/litellm/configmap.yaml`; change both together. `local/fake_provider.py` recognises the agent's prompts by phrases from `services/agent/graph.py`, so rewording those prompts can break it.

Build and deploy, with the repo root as the Docker build context:

```bash
docker build -f services/agent/Dockerfile -t <registry>/simpledoc-agent:<tag> .
kubectl apply -k k8s/agent      # also litellm, ingestion, evals, api
helm upgrade --install litellm litellm/litellm-helm --namespace simpledoc-ai --values helm/litellm-values.yaml
make provision-workspace ARGS="workspace-123 --max-budget 100 --budget-duration 30d"
```

No linter or formatter is configured.

## Architecture

```text
SQS document event → ingestion worker → LiteLLM embeddings → Qdrant
Frontend → api (HMAC auth, SSE) → agent (LangGraph) → LiteLLM chat/embed/rerank + Qdrant
Completed answer → evals (DeepEval judges via LiteLLM)
```

Services do not import each other; they communicate over HTTP, SQS and Qdrant, so some contracts are duplicated and must be changed together:

- **Qdrant payload**: written in `services/ingestion/service.py` (`tenant_id`, `document_id`, `created_at`, `status`, `chunk_index`, `text`), read in `services/agent/`. The collection name default is in both `config.py` files.
- **Model aliases** `simpledoc-chat`, `simpledoc-embedding`, `simpledoc-rerank`: defined in `k8s/litellm/configmap.yaml`, allowed per key in `scripts/init_litellm_gateway.py`, used as service defaults. The agent hardcodes the embedding alias in `services/agent/clients.py`, while ingestion reads `EMBEDDING_MODEL`; both must resolve to the same model.
- **Environment variables**: each service's `config.py`, its `k8s/<service>/external-secret.yaml`, and `.env.example`.

### Invariants

- All model traffic (chat, embeddings, rerank, eval judges) goes through the LiteLLM proxy's OpenAI-compatible API. Never add a direct provider call.
- Every Qdrant operation is filtered by `tenant_id == workspace_id`, built server-side: `QdrantAgentClient._tenant_filter` for reads, `QdrantClient.replace_document` for deletes.
- Only `services/api` is frontend-facing. It takes the workspace solely from headers signed with HMAC-SHA256 over `<workspace_id>.<timestamp>` (5-minute default window), never from the request body. The agent trusts the `workspace_id` it receives, so it must stay internal; `k8s/agent/network-policy.yaml` admits only `api-gateway` pods.
- PII masking is a default-on LiteLLM guardrail in `k8s/litellm/configmap.yaml`, not a per-key setting. It covers chat and embedding requests but not `/v1/rerank` documents. That config reads env vars as `os.environ/NAME`; `${NAME}` is not expanded.
- The `simpledoc-ai` namespace enforces the `restricted` pod security level, so workloads there must run as non-root with the matching `securityContext`.
- The ingestion worker deletes an SQS message only after a successful write; failures are left for retry and the DLQ. Point IDs are deterministic (`stable_point_id`), and events older than the stored `created_at` are skipped.
- Do not log document content or API keys. The provisioning script prints the raw virtual key only with `--show-key`, which is for local testing.

### Agent graph (`services/agent/graph.py`)

`retrieve → rerank → grade → answer`, with one `grade → refine → retrieve` correction when the context is graded irrelevant. `correction_attempt` caps the loop at one retry, after which it answers regardless. Retrieved text is treated as untrusted in the answer prompt.

### Patterns

- FastAPI services expose a `create_app(settings=None, ...)` factory, run with `uvicorn --factory`. There is deliberately no module-level `app`, so tests can import `app.py` and inject settings without that service's env vars.
- HTTP clients are thin `requests` wrappers with an injectable `session`; tests use fakes or mocks and need no live services.
- DeepEval is imported inside `DeepEvalRunner.evaluate` to keep the heavy dependency out of startup and unit tests.

### Not wired up yet

- `DocumentFilterTool` and `TableAnalystTool` are constructed by `SimpleDocAgent` but no graph node calls them, and ingestion does not write the `tables` payload field that `TableAnalystTool` reads.
- `/v1/chat/stream` splits an already completed agent answer into SSE events (`token`, `sources`, `done`); it is not true token streaming.
- Nothing calls the evals service automatically. Its workspace telemetry is in-memory per process, so it is lost on restart and not shared between replicas.
- Manifests contain placeholders (`<registry>`, `<tag>`, `<account-id>`), and the LiteLLM network policy still needs egress rules for Aurora, Redis and model providers.

`docs/PHASE_*.md` covers each area in depth, including required Secrets Manager fields. `Init-Prompt.md` holds the original scope, which requires tests and phase documentation alongside each phase's code.
