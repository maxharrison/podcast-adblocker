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
OPENAI_API_KEY=...
OPENAI_BASE_URL=https://openrouter.ai/api/v1   # or Cloudflare AI Gateway, etc.
LLM_MODEL=openai/gpt-4o-mini                   # any OpenAI-compatible model name
CF_ACCOUNT_ID=...
CF_API_TOKEN=...
S3_ENDPOINT=https://ACCOUNT_ID.r2.cloudflarestorage.com
S3_ACCESS_KEY_ID=...
S3_SECRET_ACCESS_KEY=...
S3_BUCKET_NAME=...
S3_PUBLIC_URL=https://your-bucket.r2.dev
```

## Commands

```bash
# Run
PODCAST_FEED_URLS=https://feed.xml mise run run         # Process all feeds
PODCAST_URL=https://feed.xml mise run run:single        # Process one feed
AUDIO_URL=https://example.com/ep.mp3 mise run run:url  # Ad-block a direct audio URL → output.ogg (no S3 needed)

# Test
mise run test        # Unit tests (excluding e2e)
mise run test:all    # Include e2e
mise run e2e         # E2E only
uv run pytest path/to/test.py -v  # Specific test

# Quality
mise run lint        # Ruff format (auto-fix)
mise run lint:check  # Check only (CI mode)
mise run typecheck   # Basedpyright
mise run check       # Lint + typecheck
mise run check:ci    # Check mode (for CI)

# API development
mise run api:dev     # Run API locally with hot reload (port 8000)
mise run api:run     # Run API locally

# Docker
docker build -t podcast-adblocker .                                  # Build image
docker run --rm -p 8000:8000 podcast-adblocker                       # API
docker run --rm --env-file .env \
  -e PODCAST_FEED_URLS=https://feed.xml podcast-adblocker \
  python -m src.main                                                 # Processor

# View all tasks
mise tasks
```

## Architecture

**Components** (`src/`):
- `api.py` - Read-only FastAPI (health, stats, podcasts, episodes — no auth, Tailscale-only)
- `main.py` - Pipeline orchestration; reads `PODCAST_FEED_URLS` env var, processes each feed
- `transcriber.py` - Cloudflare Whisper Large v3 Turbo (60s chunks, 3 concurrent requests)
- `advert_detector.py` - LLM ad detection (Pydantic AI + OpenAI)
- `audio_editor.py` - Segment removal (pydub), validation
- `feed_exporter.py` - R2 uploads (multipart >5MB), RSS generation
- `db.py` - SQLite episode tracking (~100 lines, replaces DynamoDB)
- `config.py` - Plain `os.environ` (no Secrets Manager)
- `podcast_downloader.py` - RSS parsing (feedparser), audio downloads (httpx)
- `models.py` - Shared Pydantic models

**Data Flow:**
```
PODCAST_FEED_URLS → get_latest_episode_metadata() → check_episode_exists()
  → download_audio() → Cloudflare Whisper (ASR, 60s chunks)
  → detect_advert_segments() [LLM] → remove_segments() [pydub]
  → export() [R2 + RSS] → db.complete_episode_processing()
```

**SQLite Schema:**
- `podcasts` — feed metadata (title, author, image_url, feed_url, etc.)
- `episodes` — per-episode status, ad segments, timing; indexed by status and updated_at

**Models** (`src/models.py`):
- `WordTimestamp` — word + start/end times (output of transcriber)
- `AdvertSegment` — ad start/end + description
- `FeedMetadata`, `EpisodeMetadata` — podcast/episode info from RSS

## Transcription Pipeline

**ASR: Cloudflare Whisper Large v3 Turbo** (`@cf/openai/whisper-large-v3-turbo`)

- Audio split into 60s chunks, up to 3 concurrent API requests
- Word-level timestamps returned by the API
- Requires `CF_ACCOUNT_ID` and `CF_API_TOKEN`

## Testing

- **Unit**: Mock HTTP with `respx`
- **E2E** (`@pytest.mark.e2e`): hits real APIs, needs credentials in `.env`
  - `tests/test_transcriber_e2e.py` — transcription accuracy vs. ground-truth fixture (≥90% WER, ≥80% timing accuracy)
  - `tests/test_pipeline_e2e.py` — full pipeline: transcribe → detect ads → remove → write `tests/output/ft-news-briefing-clean.ogg`
- **Async**: `@pytest.mark.asyncio`
- **Audio**: `Sine().to_audio_segment()` for synthetic test audio (no real podcast files)

## CI/CD

Single workflow (`.github/workflows/main.yml`):

**CI runs on all PRs and pushes to main:**
1. Install dependencies (`uv sync`)
2. Lint check + typecheck (`mise run check:ci`)
3. Run unit tests (`mise run test`)

**On pushes to main only**, a `docker` job then builds the image and pushes it to GHCR as `ghcr.io/maxharrison/podcast-adblocker:latest` (plus a commit-SHA tag).

Deployment is handled by the [server repo](https://github.com/maxharrison/server): it runs the GHCR image via podman with `--pull=newer`, so a new image is picked up automatically on the next hourly run / API restart — no server deploy needed for code changes.
