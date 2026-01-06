.PHONY: run test e2e lint run-container

run:
	@if [ -z "$(PODCAST_URL)" ]; then echo "Error: PODCAST_URL is required. Usage: make run PODCAST_URL=https://..."; exit 1; fi
	set -a && . ./.env && set +a && PODCAST_URL=$(PODCAST_URL) uv run python -m src.main

run-container:
	@echo "Building image..."
	@podman build -t podcast-adblocker:test .
	@echo ""
	@echo "Starting Lambda container in background..."
	@podman run -d --name podcast-adblocker-test \
		-p 9000:8080 \
		--env-file .env \
		-e AWS_LAMBDA_FUNCTION_TIMEOUT=900 \
		podcast-adblocker:test
	@echo ""
	@echo "Waiting for container to be ready..."
	@sleep 3
	@echo ""
	@echo "Invoking Lambda function..."
	@echo ""
	@if [ -z "$(PODCAST_URL)" ]; then echo "Error: PODCAST_URL is required. Usage: make run-container PODCAST_URL=https://..."; exit 1; fi
	@echo "Streaming logs from Lambda container:"
	@echo "========================================"
	@podman logs -f podcast-adblocker-test &
	@LOG_PID=$$!; \
	sleep 1; \
	curl -X POST "http://localhost:9000/2015-03-31/functions/function/invocations" \
		-H "Content-Type: application/json" \
		-d '{"podcast_url": "$(PODCAST_URL)"}' 2>/dev/null > /tmp/lambda-response.json; \
	sleep 2; \
	kill $$LOG_PID 2>/dev/null || true
	@echo ""
	@echo "========================================"
	@echo "Lambda Response:"
	@cat /tmp/lambda-response.json | jq '.' || cat /tmp/lambda-response.json
	@rm -f /tmp/lambda-response.json
	@echo ""
	@echo "Stopping and removing container..."
	@podman stop podcast-adblocker-test >/dev/null 2>&1
	@podman rm podcast-adblocker-test >/dev/null 2>&1
	@echo "Done!"

test:
	uv run pytest $(ARGS) -vv

e2e:
	set -a && . ./.env && set +a && uv run pytest -m e2e $(ARGS) -vv -s

lint:
	uv run ruff check --fix . && uv run ruff format .

typecheck:
	uv run basedpyright .
	