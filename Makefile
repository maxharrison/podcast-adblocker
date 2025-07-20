.PHONY: start test

start:
	set -a && . ./.env && set +a && uv run python -m source.main

test:
	uv run pytest $(ARGS) -vv
