.PHONY: test provision-workspace

test:
	python3 -m pytest -q

provision-workspace:
	python3 scripts/init_litellm_gateway.py $(ARGS)
