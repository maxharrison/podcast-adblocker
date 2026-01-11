# Podcast Adblocker

Downloads podcast episodes, transcribes with Cloudflare Whisper, detects ads using LLMs, and removes them. Uploads cleaned episodes to Cloudflare R2 with RSS feeds.

## Features

- Auto-transcription using Cloudflare Workers AI (Whisper)
- LLM-based ad detection (OpenAI GPT)
- Automated ad removal from audio
- S3/R2 storage with RSS feed generation
- Event-driven AWS Lambda deployment

## Setup

See [CONTRIBUTING.md](./CONTRIBUTING.md) for development setup.

### EventBridge Scheduling

Create an EventBridge rule for each podcast:
1. Schedule: `rate(1 day)`
2. Target: Lambda function
3. JSON input: `{"podcast_url": "https://example.com/feed.xml"}`

## Usage

```bash
# Direct execution
PODCAST_URL=https://example.com/feed.xml mise run run

# Lambda container test
PODCAST_URL=https://example.com/feed.xml mise run container:run
```

See [CONTRIBUTING.md](./CONTRIBUTING.md) for all commands.

## Deployment

### GitHub Actions (Automated)

**Secrets:** `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`

Push to `main` → CI runs → CD deploys (if CI passes)

### Manual

```bash
export IMAGE_TAG=main ECR_REGISTRY=437841102901.dkr.ecr.eu-west-2.amazonaws.com
aws ecr get-login-password --region eu-west-2 | docker login --username AWS --password-stdin $ECR_REGISTRY
mise run deploy
```

## Architecture

```
EventBridge → Lambda → Download RSS → Transcribe (60s segments, parallel)
  → Detect Ads (LLM) → Remove Ads → Upload to R2 + RSS
```

**Files:**
- `src/main.py` - Pipeline orchestration
- `src/podcast_downloader.py` - RSS & audio downloads
- `src/transcriber.py` - Cloudflare Whisper API
- `src/advert_detector.py` - LLM ad detection
- `src/audio_editor.py` - Audio manipulation
- `src/feed_exporter.py` - S3/R2 & RSS
- `src/lambda_handler.py` - Lambda entry point

See [CONTRIBUTING.md](./CONTRIBUTING.md#architecture) for details.
