# Phase 1 — LiteLLM Gateway Infrastructure

## Outcome

This phase deploys LiteLLM Proxy as the sole OpenAI-compatible gateway for SimpleDoc ARG workloads. It stores virtual keys and spend records in Aurora PostgreSQL, and uses ElastiCache Redis for distributed rate limiting and prompt caching. No downstream service should call a model provider directly.

## Repository layout

- `helm/litellm-values.yaml` — upstream LiteLLM Helm release overrides.
- `k8s/litellm/` — namespace, config, IRSA identity, secret synchronization, and network policy.
- `scripts/init_litellm_gateway.py` — workspace key provisioning through LiteLLM's Admin API.
- `tests/unit/test_init_litellm_gateway.py` — payload, tenant metadata, validation, and API-call tests.

## Prerequisites

1. An EKS cluster with the AWS Load Balancer Controller, External Secrets Operator, and an `aws-secrets-manager` `ClusterSecretStore`.
2. An Aurora PostgreSQL database reachable from the EKS worker subnets; set its TLS-enabled URL as `database_url`.
3. An ElastiCache Redis replication group reachable from the proxy security group.
4. A Secrets Manager secret named `simpledoc/arg/litellm` with `database_url`, `redis_host`, `redis_password`, `master_key`, `salt_key`, `chat_model`, `chat_model_api_key`, `embedding_model`, `embedding_model_api_key`, `rerank_model`, and `rerank_model_api_key` fields.
5. An IRSA role granted least-privilege `secretsmanager:GetSecretValue` access to that secret.

## Deploy

Apply prerequisite resources and secrets first, then:

```bash
kubectl apply -k k8s/litellm
helm upgrade --install litellm litellm/litellm-helm --namespace simpledoc-ai \
  --values helm/litellm-values.yaml
```

Pin the chart and image versions after compatibility validation; `stable` is deliberately not a production release lock.

## Workspace isolation and guardrails

Provision exactly one virtual key per workspace:

```bash
export LITELLM_BASE_URL=https://litellm.internal.example.com
export LITELLM_MASTER_KEY='...'
python scripts/init_litellm_gateway.py workspace-123 --max-budget 100 --budget-duration 30d
```

The script places the workspace ID into LiteLLM key metadata as `tenant_id` (LiteLLM rejects a metadata field named `workspace_id`), limits accepted model aliases, and applies a hard per-key budget. PII masking does not depend on the key: the `mask_sensitive_data` guardrail in `k8s/litellm/configmap.yaml` is on by default for every key. It masks US SSNs, card numbers, IBANs, email addresses, and US phone numbers in chat and embedding requests. It does **not** mask the documents in `/v1/rerank` requests, so the rerank provider receives that text unmasked. The caller must deliver the returned key to the workspace via the platform secret-delivery flow; this script does not deliver or store it, and prints it only with `--show-key`, which is for local testing. The ingestion and agent services in later phases must additionally enforce `tenant_id == workspace_id` in every vector query—LiteLLM key metadata alone is not sufficient data-plane authorization.

## Validation

```bash
python3 -m pip install -r requirements-dev.txt
python3 -m pytest -q
```

Before production rollout, verify that the proxy can reach Aurora, Redis, and approved model endpoints, that rejected keys cannot invoke models, and that a key stops serving requests after its budget is exhausted.

## Security operations

- Rotate `master_key` and `salt_key` through Secrets Manager, then restart proxy pods in a controlled rollout.
- Restrict inbound traffic to cluster workloads and restrict egress to DNS, Aurora, Redis, telemetry, and approved model endpoints. Extend the placeholder egress CIDRs before enforcement.
- Audit virtual-key issuance and spend logs in Aurora; alert on anomalous spend and repeated authorization failures.
- Keep raw document content and API keys out of logs, Helm values, and Kubernetes ConfigMaps.
