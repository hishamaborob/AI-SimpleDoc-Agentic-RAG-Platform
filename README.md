# SimpleDoc Agentic RAG Platform

Ask questions about your SimpleDoc documents and get answers based on their content, with sources. Each customer ("workspace") can only search its own documents.

You can run it on your own machine without an AWS account or a model API key. It is designed for AWS EKS in production, but is [not ready to deploy yet](#deploy-to-aws).

**New here?** Read the step-by-step article: [One AI App, Many Customers: Build a RAG System That Keeps Documents Separate](https://medium.com/@hisham.aborob/one-ai-app-many-customers-build-a-rag-system-that-keeps-documents-separate-cd466d725eca)

- [Quick start](#quick-start)
- [Everyday commands](#everyday-commands)
- [Troubleshooting](#troubleshooting)
- [Use real AI models](#use-real-ai-models)
- [How it works](#how-it-works)
- [Deploy to AWS](#deploy-to-aws)
- [More documentation](#more-documentation)

## Quick start

You need Git, Python 3.10 or later, and Docker running.

### 1. Install (once)

```bash
git clone https://github.com/hishamaborob/AI-SimpleDoc-Agentic-RAG-Platform.git
cd AI-SimpleDoc-Agentic-RAG-Platform
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements-dev.txt \
  -r services/ingestion/requirements.txt \
  -r services/agent/requirements.txt \
  -r services/evals/requirements.txt \
  -r services/api/requirements.txt
cp .env.example .env
```

The values in `.env` work as they are.

### 2. Start the background services

```bash
make local-up
```

This starts LiteLLM, Qdrant, Postgres and a fake AI model in Docker. The first run takes longer because it downloads the images.

### 3. Start the agent and the API

Each one needs its own terminal, which must **stay open**. Run the commands from the project folder. Wait for `Application startup complete` in both.

**Terminal 1**

```bash
source .venv/bin/activate
make run-agent
```

**Terminal 2**

```bash
source .venv/bin/activate
make run-api
```

### 4. Load a document and ask a question

**Terminal 3**

```bash
source .venv/bin/activate
make local-ingest
make local-ask Q="What are the payment terms?"
```

You should see something like:

```text
[fake model] Best matching text: Document sample: Sample Services Agreement ... invoices are due within 30 days of receipt. ...
Sources: sample
```

The fake model doesn't understand questions. It matches shared words and quotes the best passage, which is enough to check that everything works.

### 5. Stop

Press Ctrl+C in terminals 1 and 2, then run `make local-down`. Your documents are kept for next time.

## Everyday commands

Activate the virtual environment first in each new terminal: `source .venv/bin/activate`

| Command | What it does |
| --- | --- |
| `make local-up` | Start the Docker services |
| `make run-agent` | Run the agent on port 8080 |
| `make run-api` | Run the API on port 8000 |
| `make local-ingest` | Load `local/sample.txt` into `workspace-123` |
| `make local-ingest WORKSPACE=my-workspace FILE=path/to/file.txt` | Load your own text file |
| `make local-ask Q="..."` | Ask `workspace-123` a question |
| `make local-ask WORKSPACE=my-workspace Q="..."` | Ask a different workspace |
| `make local-down` | Stop the Docker services and keep the data |
| `make local-reset` | Stop them and **delete** all local documents and keys |
| `make test` | Run the tests; nothing else needs to be running |

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `externally-managed-environment` | Create and activate the virtual environment (step 1) |
| `No module named ...` or `uvicorn: No such file or directory` | Run `source .venv/bin/activate` in this terminal |
| `Missing required environment variables` | Run `cp .env.example .env`, and start services with the `make` commands |
| `The API is not running` | Run `make run-api` in another terminal and leave it open |
| `502 Server Error` | Check that `make run-agent` and `make local-up` are running, then look in the agent's terminal for the cause |
| `Sources: none` | Load a document into that workspace first; with the fake model, use words that appear in it |
| `400` from `make provision-workspace` | That workspace already has a key; each can have only one |

## Use real AI models

1. In `.env`, uncomment and fill in the optional chat and embedding settings. The fake reranker can stay.
2. Run `make local-reset`, because different embedding models can't share stored data.
3. Run `make local-up`, then load your documents again.

Your document text is sent to the provider you choose. Common personal data, such as email addresses and card numbers, is masked in chat and embedding requests but **not** in rerank requests.

### Optional: a key with a spending limit

Local services use the LiteLLM admin key by default. To try a limited key for one workspace:

```bash
make provision-workspace ARGS="workspace-123 --max-budget 5 --show-key"
```

Set the printed key as `LITELLM_API_KEY` in `.env`, then restart the agent.

## How it works

```text
Loading:  document → ingestion → LiteLLM (embeddings) → Qdrant
Asking:   question → API → agent → Qdrant (search) + LiteLLM (rerank, chat) → answer
```

1. **Ingestion** splits a document into sections and stores them in Qdrant, a search database. In production it reads events from an AWS SQS queue; `make local-ingest` skips the queue.
2. **The API** checks the signed workspace identity and passes the question to the agent.
3. **The agent** finds matching sections in that workspace and checks that they are relevant. If they aren't, it rewords the search and tries once more, then answers.
4. **Evals** can score answers for quality. It is a separate service that nothing calls automatically yet.

Rules the code relies on:

- All AI requests go through LiteLLM, never directly to a provider.
- Every search and delete in Qdrant is limited to one workspace.
- Only the API may be reachable by users. The agent, Qdrant, LiteLLM and evals must stay internal.
- Secrets never go in Git.

| Folder | Contents |
| --- | --- |
| `services/` | The four services: `ingestion`, `agent`, `api`, `evals` |
| `local/`, `docker-compose.yml` | Local testing setup |
| `scripts/` | Workspace keys and the local ingest/ask helper |
| `tests/` | Unit, integration and API security tests |
| `k8s/`, `helm/`, `observability/` | AWS deployment and monitoring configuration |
| `docs/` | Detailed guides |

## Deploy to AWS

All five planned phases are built, but these issues need to be resolved first:

- `helm/litellm-values.yaml` must be checked against the LiteLLM chart version you choose, including its pod security settings.
- Workspace spending limits don't apply yet, because the agent uses one key for every workspace.
- Very large documents and slow batches need more work in ingestion.
- The API can time out before a slow agent request finishes.
- Placeholders such as `<registry>`, `<tag>` and `<account-id>` must be replaced, and LiteLLM's network policy needs rules for its database, Redis and model providers.

The cluster needs IRSA, network policy enforcement and the External Secrets Operator, plus Aurora PostgreSQL, ElastiCache Redis, SQS with a dead-letter queue, and Qdrant. The [Phase 1 guide](docs/PHASE_1_GATEWAY_INFRA.md) covers installing LiteLLM and the secrets it needs. Each part is then applied with:

```bash
kubectl apply -k k8s/litellm    # then ingestion, agent, evals, api
```

## More documentation

- [Architecture overview](docs/ARCHITECTURE_OVERVIEW.md)
- [Phase 1: LiteLLM gateway](docs/PHASE_1_GATEWAY_INFRA.md)
- [Phase 2: Ingestion](docs/PHASE_2_INGESTION.md)
- [Phase 3: Agent](docs/PHASE_3_ARG_ENGINE.md)
- [Phase 4: Evaluations and telemetry](docs/PHASE_4_EVALS_TELEMETRY.md)
- [Phase 5: API and security](docs/PHASE_5_API_E2E.md)
- [Original project brief](Init-Prompt.md)

## License

[MIT](LICENSE)
