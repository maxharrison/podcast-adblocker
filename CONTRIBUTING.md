# Contributing

## Setup

```bash
# Install ffmpeg (required for pydub)
sudo apt-get install ffmpeg  # Ubuntu/Debian
# OR: brew install ffmpeg     # macOS

# Install dependencies
mise install && mise run install
```

**Environment variables** (`.env`):
```bash
CLOUDFLARE_ACCOUNT_ID=...
CLOUDFLARE_API_TOKEN=...
OPENAI_API_KEY=...
OPENAI_BASE_URL=https://gateway.ai.cloudflare.com/v1/ACCOUNT_ID/podcast-adblocker/openai
S3_ENDPOINT=https://ACCOUNT_ID.r2.cloudflarestorage.com
S3_ACCESS_KEY_ID=...
S3_SECRET_ACCESS_KEY=...
S3_BUCKET_NAME=...
S3_PUBLIC_URL=https://your-bucket.r2.dev
API_KEY=...  # For API auth (auto-generated if not set)
```

## Commands

```bash
# Run
PODCAST_URL=https://feed.xml mise run run
PODCAST_URL=https://feed.xml mise run container:run  # Lambda container

# Test
mise run test        # Unit tests
mise run test:all    # Include e2e
mise run e2e         # E2E only
uv run pytest path/to/test.py -v  # Specific test

# Quality
mise run lint        # Ruff format (auto-fix)
mise run lint:check  # Check only (CI mode, fails if issues)
mise run typecheck   # Basedpyright
mise run check       # Lint + typecheck
mise run check:ci    # Check mode (for CI)

# API development
mise run api:dev      # Run API locally with hot reload
mise run api:run      # Run API locally

# View all
mise tasks
```

## SAM Development

### SAM Commands

```bash
# Validate SAM template
mise run sam:validate

# Build SAM application
mise run sam:build

# Deploy to AWS
mise run sam:deploy

# Setup secrets
mise run sam:setup-secrets

# Local invoke (requires env.json)
PODCAST_URL=https://... mise run sam:local:invoke
```

### Infrastructure as Code

The Lambda infrastructure is defined in `template.yaml` using AWS SAM:
- Single Lambda function with container image and Function URL
- DynamoDB table for episode and subscription tracking
- ECR repository
- EventBridge hourly scheduling rule
- IAM permissions
- Secrets Manager integration

**Secrets Management:**
- All credentials stored in AWS Secrets Manager
- Lambda retrieves secrets at runtime via `src/config.py`
- Local development falls back to `.env` file
- Use `mise run sam:setup-secrets` to create/update secrets

**Adding New Podcasts:**

Podcasts are managed via the API (no template.yaml changes needed):
```bash
curl -X POST "https://your-url/podcasts?api_key=..." \
  -H "Content-Type: application/json" \
  -d '{"feed_url": "https://example.com/feed.xml"}'
```

**Testing SAM Deployment:**
```bash
# Validate template
mise run sam:validate

# Local testing (requires env.json with credentials)
# Copy env.json.example to env.json and fill in values
sam build
echo '{"action":"process_all"}' | sam local invoke PodcastAdblockerFunction --env-vars env.json
```

## Architecture

**Components** (`src/`):
- `api.py` - FastAPI application (endpoints, auth, DynamoDB client, models)
- `lambda_handler.py` - Lambda entry point (Mangum for HTTP, direct invocation for EventBridge)
- `main.py` - Pipeline orchestration
- `podcast_downloader.py` - RSS parsing (feedparser), audio downloads (httpx)
- `transcriber.py` - Cloudflare Whisper, 60s segments, parallel processing (max 3 concurrent), retry logic
- `advert_detector.py` - LLM ad detection (Pydantic AI + OpenAI)
- `audio_editor.py` - Segment removal (pydub), validation
- `feed_exporter.py` - S3/R2 uploads (multipart >5MB), RSS generation
- `db_tracker.py` - DynamoDB episode tracking
- `config.py` - Secrets retrieval (Secrets Manager or env vars)

**Data Flow:**
```
RSS -> get_latest_episode_metadata() -> check_episode_exists() -> download_audio()
  -> transcribe() [split 60s, parallel, combine] -> detect_advert_segments() [LLM]
  -> remove_segments() [validate, inverse, concat] -> export() [S3 + RSS]
  -> track_in_dynamodb() [status, ad_segments, durations]
```

**DynamoDB Schema:**
- `pk`: `PODCAST#{feed_guid}` - Partition by podcast
- `sk`: `METADATA` or `EPISODE#{episode_guid}` - Podcast vs episode
- `pk`: `SUBSCRIPTION#{feed_url_hash}` - Podcast subscriptions (before first process)
- GSI1: `StatusTimestampIndex` - Filter by status, list all podcasts/subscriptions
- GSI2: `AllEpisodesIndex` - List all recent episodes

**Models** (`src/models.py`):
- `WordTimestamp` - Word + start/end times
- `AdvertSegment` - Ad start/end + description
- `FeedMetadata`, `EpisodeMetadata` - Podcast info

## Testing

- **Unit**: Mock HTTP with `respx`
- **E2E**: `@pytest.mark.e2e`, needs API credentials
- **Async**: `@pytest.mark.asyncio`
- **Mock sleep**: `@patch("asyncio.sleep", return_value=None)` (avoid delays)
- **Audio**: `AudioSegment.silent()`, `Sine().to_audio_segment()` (synthetic)

## CI/CD

Single workflow (`.github/workflows/main.yml`):

**Test job** - Runs on all PRs and pushes:
- Installs dependencies (cached: mise tools, uv packages)
- Runs `mise run check:ci` (lint + typecheck)
- Runs `mise run test`

**Deploy job** - Only runs on main branch after tests pass:
- `needs: test` - Waits for tests to succeed
- `if: github.ref == 'refs/heads/main'` - Only deploys from main
- Installs AWS SAM CLI
- Runs `sam build` (builds container image)
- Runs `sam deploy` (deploys to AWS CloudFormation)

The deploy job uses SAM to manage all infrastructure (Lambda, ECR, EventBridge, IAM roles).

## Constants

- `SEGMENT_LENGTH = 60` - Audio chunks
- `TIMEOUT = 240` - API timeout (4min)
- `MAX_RETRIES = 5` - Retry attempts
- `MAX_CONCURRENT_REQUESTS = 3` - Parallel limit
