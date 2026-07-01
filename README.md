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

This project is deployed as a Docker image. CI builds and pushes `ghcr.io/maxharrison/podcast-adblocker` (tags: `latest` and the commit SHA) on every push to main. The [server repo](https://github.com/maxharrison/server) runs the image via `virtualisation.oci-containers` (podman): a long-running container serves the read-only API, and an hourly systemd timer runs the processor (`python -m src.main`) in a one-shot container. Both use `--pull=newer`, so the server picks up new images automatically — no server-repo change needed to ship code updates.

The GHCR package must be public (or the server needs registry credentials configured for podman).

**Secrets** (`secrets/podcast-adblocker.age` in the server repo):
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

Then push the server repo to main — its CI/CD deploys the config change. Code changes in this repo only need a push to main here: CI publishes a new image and the server pulls it on the next run.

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
systemd timer (hourly) → podman run ghcr.io/maxharrison/podcast-adblocker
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
