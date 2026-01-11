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

# View all
mise tasks
```

## Architecture

**Components** (`src/`):
- `podcast_downloader.py` - RSS parsing (feedparser), audio downloads (httpx)
- `transcriber.py` - Cloudflare Whisper, 60s segments, parallel processing (max 3 concurrent), retry logic
- `advert_detector.py` - LLM ad detection (Pydantic AI + OpenAI)
- `audio_editor.py` - Segment removal (pydub), validation
- `feed_exporter.py` - S3/R2 uploads (multipart >5MB), RSS generation
- `main.py` - Pipeline orchestration
- `lambda_handler.py` - AWS Lambda entry

**Data Flow:**
```
RSS → get_latest_episode_metadata() → check_episode_exists() → download_audio()
  → transcribe() [split 60s, parallel, combine] → detect_advert_segments() [LLM]
  → remove_segments() [validate, inverse, concat] → export() [S3 + RSS]
```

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
- Runs `mise run deploy` (build, tag, push, update Lambda)

All logic in `mise.toml` - test locally before CI.

## Constants

- `SEGMENT_LENGTH = 60` - Audio chunks
- `TIMEOUT = 240` - API timeout (4min)
- `MAX_RETRIES = 5` - Retry attempts
- `MAX_CONCURRENT_REQUESTS = 3` - Parallel limit
