.PHONY: run test e2e lint

run:
	set -a && . ./.env && set +a && uv run python -m source.main

test:
	uv run pytest $(ARGS) -vv

e2e:
	set -a && . ./.env && set +a && uv run pytest -m e2e $(ARGS) -vv -s

lint:
	uv run ruff check --fix . && uv run ruff format .

typecheck:
	uv run basedpyright .
	