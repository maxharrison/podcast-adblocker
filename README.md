# Podcast Adblocker

Downloads podcast episodes, transcribes with Cloudflare Whisper, detects ads using LLMs, and removes them. Uploads cleaned episodes to Cloudflare R2 with RSS feeds.

> currently disabled the events as I am still deving and dont want to waste credits.

## Features

- Auto-transcription using Cloudflare Workers AI (Whisper)
- LLM-based ad detection (OpenAI GPT)
- Automated ad removal from audio
- S3/R2 storage with RSS feed generation
- Event-driven AWS Lambda deployment
- DynamoDB tracking for processed episodes
- REST API for managing podcasts and monitoring

## Setup

See [CONTRIBUTING.md](./CONTRIBUTING.md) for development setup.

### Deployment

This project uses AWS SAM for infrastructure as code.

#### Initial Setup

1. Install AWS SAM CLI:
   ```bash
   pip install aws-sam-cli
   # or: brew install aws-sam-cli
   ```

2. Create secrets in AWS Secrets Manager:
   ```bash
   mise run sam:setup-secrets
   ```

   This will:
   - Upload your `.env` credentials to Secrets Manager
   - Auto-generate an `API_KEY` for API authentication (or use one from `.env`)
   - Output the Secret ARN to add to `samconfig.toml`:
   ```toml
   parameter_overrides = "SecretsArn=arn:aws:..."
   ```

3. Deploy the stack:
   ```bash
   mise run sam:deploy
   ```

#### Adding New Podcasts

Podcasts are managed via the API and stored in DynamoDB:

```bash
# Add a new podcast subscription
curl -X POST "https://your-url.lambda-url.region.on.aws/podcasts?api_key=YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"feed_url": "https://example.com/feed.xml"}'
```

The podcast will be processed on the next hourly run (or trigger manually with POST /process).

## Usage

```bash
# Direct execution
PODCAST_URL=https://example.com/feed.xml mise run run

# Lambda container test
PODCAST_URL=https://example.com/feed.xml mise run container:run
```

See [CONTRIBUTING.md](./CONTRIBUTING.md) for all commands.

## CI/CD

### GitHub Actions (Automated)

**Secrets:** `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`

Push to `main` -> Tests run -> SAM deploys (if tests pass)

The workflow:
1. Runs tests and type checking
2. Builds the SAM application (Docker container)
3. Deploys to AWS using SAM CLI

### Manual Deployment

```bash
mise run sam:deploy
```

## API Endpoints

The Lambda exposes a Function URL with the following endpoints:

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/health` | No | Health check |
| GET | `/stats` | Yes | Aggregate statistics |
| GET | `/podcasts` | Yes | List subscribed podcasts |
| POST | `/podcasts` | Yes | Add new podcast subscription |
| GET | `/episodes` | Yes | List episodes (filters: `status`, `podcast_id`, `limit`) |
| GET | `/episodes/{feed_guid}/{episode_guid}` | Yes | Episode details with ad segments |

**Authentication:** Pass `?api_key=YOUR_API_KEY` as a query parameter.

**Examples:**
```bash
# Check health
curl "https://your-url.lambda-url.region.on.aws/health"

# Get stats
curl "https://your-url.lambda-url.region.on.aws/stats?api_key=YOUR_API_KEY"

# Add a podcast
curl -X POST "https://your-url.lambda-url.region.on.aws/podcasts?api_key=YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"feed_url": "https://example.com/feed.xml"}'
```

## Architecture

```
EventBridge (hourly) -> Lambda (process_all action)
                            |
                            v
                    Read podcasts from DynamoDB
                            |
                            v
                    For each podcast:
                      Download RSS -> Transcribe (60s segments, parallel)
                        -> Detect Ads (LLM) -> Remove Ads
                        -> Upload to R2 + RSS -> Track in DynamoDB

Dashboard/API -----------> Lambda (Function URL) -> FastAPI
```

**Files:**
- `src/main.py` - Pipeline orchestration
- `src/api.py` - FastAPI application with all endpoints
- `src/lambda_handler.py` - Lambda entry point (Mangum + direct invocation)
- `src/podcast_downloader.py` - RSS & audio downloads
- `src/transcriber.py` - Cloudflare Whisper API
- `src/advert_detector.py` - LLM ad detection
- `src/audio_editor.py` - Audio manipulation
- `src/feed_exporter.py` - S3/R2 & RSS
- `src/db_tracker.py` - DynamoDB episode tracking

See [CONTRIBUTING.md](./CONTRIBUTING.md#architecture) for details.
