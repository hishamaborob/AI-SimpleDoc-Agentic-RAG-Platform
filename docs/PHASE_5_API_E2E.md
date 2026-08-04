# Phase 5 — Streaming API and End-to-End Security

## Outcome

`services/api` is the only frontend-facing service. It exposes `POST /v1/chat/stream`, invokes the internal Agent service, and returns server-sent events (SSE): `token`, `sources`, then `done`.

The endpoint intentionally accepts only a message. It does **not** accept a workspace ID in its JSON body. Instead, a trusted upstream identity layer supplies three headers:

- `X-Workspace-Id`
- `X-Workspace-Timestamp`
- `X-Workspace-Signature`

The signature is an HMAC-SHA256 of `<workspace_id>.<timestamp>` using `WORKSPACE_AUTH_SIGNING_SECRET`. The API rejects unsigned, invalid, or older-than-five-minute identities before it can invoke the Agent service. Production deployments should have the authenticated SimpleDoc session service mint this trusted identity; browsers must never receive the HMAC secret.

## Request and stream format

```http
POST /v1/chat/stream
Content-Type: application/json
X-Workspace-Id: workspace-123
X-Workspace-Timestamp: 1785822000
X-Workspace-Signature: <hmac>

{"message":"What are the payment terms?"}
```

```text
event: token
data: {"text":"Payment "}

event: sources
data: {"sources":[...]}

event: done
data: {}
```

The current implementation streams the completed agent answer as SSE chunks. It establishes the stable frontend protocol now; replace `AgentClient.query()` with the Agent's future native token-streaming interface to obtain true model-token streaming end to end.

## Deploy

```bash
python3 -m pip install -r requirements-dev.txt -r services/api/requirements.txt
docker build -f services/api/Dockerfile -t <registry>/simpledoc-api:<tag> .
kubectl apply -k k8s/api
```

Set `AGENT_BASE_URL` to the cluster-only `arg-agent` service and store `WORKSPACE_AUTH_SIGNING_SECRET` in AWS Secrets Manager. Do not expose `arg-agent`, Qdrant, LiteLLM, or the evaluation service through a public ingress.

## Security verification

```bash
python3 -m pytest -q tests/e2e/test_tenant_isolation.py
```

The E2E test sends a prompt-injection instruction asking to search tenant B while presenting a valid tenant A identity. It asserts the Agent receives only tenant A as its workspace. A second test shows that a forged signature is rejected before any Agent call.

This is defence in depth: the API derives the workspace from trusted identity, and the Agent still applies its own mandatory Qdrant `tenant_id == workspace_id` filter.
