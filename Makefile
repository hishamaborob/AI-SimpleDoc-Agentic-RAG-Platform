.PHONY: test provision-workspace local-up local-down local-reset run-agent run-api local-ingest local-ask

WORKSPACE ?= workspace-123
FILE ?= local/sample.txt
Q ?= What are the payment terms?
export Q
LOAD_ENV = set -a; [ ! -f .env ] || . ./.env; set +a;

test:
	python3 -m pytest -q

provision-workspace:
	$(LOAD_ENV) python3 scripts/init_litellm_gateway.py $(ARGS)

# Local testing: start the stack, run the agent and API in separate terminals, then ingest and ask.
local-up:
	docker compose up -d --wait

local-down:
	docker compose down

# Deletes all local documents, keys and spend records.
local-reset:
	docker compose down -v

run-agent:
	uvicorn --factory services.agent.app:create_app --env-file .env --host 127.0.0.1 --port 8080

run-api:
	uvicorn --factory services.api.app:create_app --env-file .env --host 127.0.0.1 --port 8000

local-ingest:
	$(LOAD_ENV) python3 -m scripts.local_demo ingest $(WORKSPACE) $(FILE)

local-ask:
	$(LOAD_ENV) python3 -m scripts.local_demo ask $(WORKSPACE) "$$Q"
