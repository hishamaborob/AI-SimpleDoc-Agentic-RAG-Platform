# Phase 3 — Agentic RAG Engine

## Outcome

`services/agent` is an internal FastAPI service that runs a LangGraph workflow:

```text
retrieve → rerank → grade relevance → answer
                            │
                    irrelevant (once)
                            ↓
                  refine query → retrieve
```

The graph uses `StateGraph` and compiles to an executable workflow. Every model operation goes through LiteLLM: embeddings (`/v1/embeddings`), reranking (`/v1/rerank`), and chat completions (`/v1/chat/completions`). It does not import a model-provider SDK.

## Tenant boundary

`VectorSearchTool` and `DocumentFilterTool` accept the server-provided `workspace_id` and construct their Qdrant filter internally. Every Qdrant query has `tenant_id == workspace_id`; a caller cannot append or replace this filter. `TableAnalystTool` works only from the already tenant-filtered document results.

The agent endpoint is internal-only during this phase. Phase 5 must authenticate the frontend request and derive `workspace_id` from its trusted identity before it invokes `/v1/agent/query`; never trust a browser-supplied workspace ID for authorization.

## Tools

- `VectorSearchTool` embeds the query through LiteLLM, then queries Qdrant with a mandatory tenant filter.
- `DocumentFilterTool` queries tenant-scoped document metadata, including optional status and created-after constraints.
- `TableAnalystTool` aggregates numeric line-item totals stored in each document's `tables` metadata. Extend Phase 2 parsing to emit this field when SimpleDoc table data is available.

## Relevance correction

The relevance grader receives the question plus truncated context and must return JSON. If it marks the result irrelevant, the graph invokes a query-refinement node and repeats retrieval once. It will then answer from the resulting context even if still irrelevant, avoiding unbounded request cost and loops.

Retrieved document text is explicitly treated as untrusted data in the answer prompt. This mitigates, but does not replace, the tenant filters and authentication boundary.

## Run and deploy

Set `LITELLM_BASE_URL`, `LITELLM_API_KEY`, `QDRANT_URL`, plus optional `QDRANT_COLLECTION`, `CHAT_MODEL`, and `RERANK_MODEL`.

```bash
python3 -m pip install -r requirements-dev.txt -r services/agent/requirements.txt
uvicorn --factory services.agent.app:create_app --env-file .env --host 0.0.0.0 --port 8080
docker build -f services/agent/Dockerfile -t <registry>/simpledoc-agent:<tag> .
kubectl apply -k k8s/agent
```

The LiteLLM virtual key for this deployment must permit only the required aliases: `simpledoc-embedding`, `simpledoc-chat`, and `simpledoc-rerank`. Place it in the agent runtime secret; never in a deployment manifest.

## Tests

```bash
python3 -m pytest -q tests/integration/test_agent_graph.py
```

The integration test runs the compiled workflow against deterministic fakes and proves that an irrelevant first retrieval triggers exactly one correction and that both retrievals retain the original workspace ID. Add environment tests with a disposable Qdrant collection before release: seed two workspaces, use direct and prompt-injection queries, and assert no tenant B point appears in tenant A results.

## References

- [LangGraph graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)
- [LangGraph `StateGraph` reference](https://reference.langchain.com/python/langgraph/graph/state/StateGraph)
