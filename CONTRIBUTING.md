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

# View all tasks
mise tasks
```

## Architecture

**Components** (`src/`):
- `api.py` - Read-only FastAPI (health, stats, podcasts, episodes — no auth, Tailscale-only)
- `main.py` - Pipeline orchestration; reads `PODCAST_FEED_URLS` env var, processes each feed
- `transcriber.py` - Parakeet TDT 0.6b v2 (ASR via onnx-asr) + MMS forced alignment (ctc-forced-aligner)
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
  → download_audio() → Parakeet TDT (ASR) → MMS forced alignment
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

**ASR: `nvidia/parakeet-tdt-0.6b-v2`** via `onnx-asr`

- ~10x realtime on CPU (2hr podcast ≈ 12 min on M-series, ≈ 25-40 min on the 8GB home server)
- Pure ONNX (~600MB), no PyTorch needed for ASR
- Models cached in `MODEL_CACHE_DIR` / `HF_HOME` (default: `./models/` or `/var/lib/podcast-adblocker/models/`)

**Alignment: `ctc-forced-aligner` with MMS-300m**

- Re-aligns word boundaries against audio after ASR
- ±80ms accuracy (vs ±1s raw TDT timestamps)
- Requires torch/torchaudio

## Testing

- **Unit**: Mock HTTP with `respx`; mock ML models via `patch.object`
- **E2E**: `@pytest.mark.e2e`, needs real credentials in `.env`
- **Async**: `@pytest.mark.asyncio`
- **Audio**: `Sine().to_audio_segment()` for synthetic test audio (no real podcast files)

## CI/CD

Single workflow (`.github/workflows/main.yml`):

**CI runs on all PRs and pushes to main:**
1. Install dependencies (`uv sync`)
2. Lint check + typecheck (`mise run check:ci`)
3. Run unit tests (`mise run test`)

Deployment is handled by the [server repo](https://github.com/maxharrison/server) — pushing to main there triggers a NixOS deploy.
