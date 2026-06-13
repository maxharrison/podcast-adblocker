# Podcast Adblocker

Downloads podcast episodes, transcribes locally with Parakeet TDT + MMS forced alignment, detects ads using LLMs, and removes them. Uploads cleaned episodes to Cloudflare R2 with RSS feeds.

## Features

- Cloud transcription using Cloudflare Whisper Large v3 Turbo (60s chunks, 3 concurrent requests)
- Word-level timestamps from Whisper API
- LLM-based ad detection (OpenAI-compatible via Cloudflare AI Gateway)
- Audio ad removal and re-encoding
- Cloudflare R2 storage with public RSS feed hosting
- SQLite episode tracking
- Read-only FastAPI monitoring API

## Setup

See [CONTRIBUTING.md](./CONTRIBUTING.md) for development setup.

### Deployment (NixOS home server)

This project runs as a NixOS module in the [server repo](https://github.com/maxharrison/server).

**Secrets** (`secrets/podcast-adblocker.age`):
```bash
OPENAI_API_KEY=...
OPENAI_BASE_URL=https://gateway.ai.cloudflare.com/v1/ACCOUNT_ID/podcast-adblocker/openai
LLM_MODEL=openai/gpt-4o-mini
CF_ACCOUNT_ID=...
CF_API_TOKEN=...
S3_ENDPOINT=https://ACCOUNT_ID.r2.cloudflarestorage.com
S3_ACCESS_KEY_ID=...
S3_SECRET_ACCESS_KEY=...
S3_BUCKET_NAME=...
S3_PUBLIC_URL=https://your-bucket.r2.dev
```

**Adding podcasts** — edit `hosts/max-server/configuration.nix` in the server repo:
```nix
services.podcast-adblocker = {
  enable = true;
  feedUrls = [ "https://feeds.example.com/podcast.xml" ];
};
```

Then push to main — the server's CI/CD deploys automatically.

## Usage

```bash
# Process all podcasts from PODCAST_FEED_URLS
mise run run

# Process a single podcast
PODCAST_URL=https://example.com/feed.xml mise run run:single
```

See [CONTRIBUTING.md](./CONTRIBUTING.md) for all commands.

## API Endpoints

The read-only API runs at `https://max-server.tail9bc917.ts.net:8320` (Tailscale-only).

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |
| GET | `/stats` | Aggregate statistics |
| GET | `/podcasts` | List processed podcasts |
| GET | `/episodes` | List episodes (filters: `status`, `podcast_id`, `limit`) |
| GET | `/episodes/{feed_guid}/{episode_guid}` | Episode details with ad segments |

## Architecture

```
systemd timer (hourly)
        |
        v
  src/main.py  ←  PODCAST_FEED_URLS env var
        |
        v
  Download RSS → Download audio
        |
        v
  Cloudflare Whisper Large v3 Turbo (ASR) → word timestamps
        |
        v
  LLM ad detection → Remove ad segments
        |
        v
  Upload to R2 → Generate RSS → Track in SQLite

FastAPI (read-only) → SQLite
```

**Files:**
- `src/main.py` - Pipeline orchestration and CLI entrypoint
- `src/api.py` - Read-only FastAPI monitoring endpoints
- `src/transcriber.py` - Cloudflare Whisper Large v3 Turbo (ASR, word timestamps)
- `src/db.py` - SQLite episode tracking
- `src/config.py` - Plain `os.environ` config
- `src/podcast_downloader.py` - RSS & audio downloads
- `src/advert_detector.py` - LLM ad detection
- `src/audio_editor.py` - Audio segment removal
- `src/feed_exporter.py` - R2 uploads & RSS generation
- `src/models.py` - Shared data models

See [CONTRIBUTING.md](./CONTRIBUTING.md#architecture) for details.
