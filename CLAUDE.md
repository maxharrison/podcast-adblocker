# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Don't use sub-agents.

## Project Overview

A uv Python application that downloads podcast episodes, transcribes them using Cloudflare's Whisper API, and processes the transcription with word-level timestamps. The goal is to enable ad detection and removal from podcasts.

When running anything in Python, always use `mise` tasks. Use `mise run <task>` for running tasks defined in `mise.toml`, or directly use `uv run` for specific commands not covered by tasks.

## Development Commands

### Setup
```bash
# Install tools (Python 3.13, uv) and dependencies
mise install
mise run install
```

### Testing
```bash
# Run all tests (excluding e2e)
mise run test

# Run all tests including e2e
mise run test:all

# Run e2e tests only (requires API credentials)
mise run e2e

# Run specific test file
uv run pytest tests/test_transcriber.py

# Run with verbose output
uv run pytest -v

# Run specific test method
uv run pytest tests/test_transcriber.py::TestTranscriber::test_transcribe_cloudflare_whisper_success
```

### Linting & Type Checking
```bash
mise run lint       # Lint and format with ruff
mise run typecheck  # Type check with basedpyright
mise run check      # Run both lint and typecheck
```

### Running the Application
```bash
# Direct execution
PODCAST_URL=https://example.com/feed.xml mise run run

# Container execution (Lambda simulation)
PODCAST_URL=https://example.com/feed.xml mise run container:run
```

### Deployment Tasks
```bash
mise run deploy              # Full deployment pipeline
mise run deploy:build        # Build Docker image
mise run deploy:tag          # Tag image for ECR
mise run deploy:push         # Push image to ECR
mise run deploy:update-lambda # Update Lambda function
```

### Available Tasks
View all tasks: `mise tasks`

## CI/CD

All GitHub Actions workflows use Mise tasks:
- **CI Pipeline** (`.github/workflows/ci.yml`): Runs on PRs and pushes to main
  - Installs Mise
  - Runs `mise run install`, `mise run lint`, `mise run typecheck`, `mise run test`

- **CD Pipeline** (`.github/workflows/cd.yml`): Runs AFTER CI succeeds on main
  - Only triggers after CI workflow completes successfully
  - Installs Mise
  - Configures AWS credentials and ECR login
  - Runs `mise run deploy` (builds, tags, pushes Docker image, updates Lambda)
  - Can also be triggered manually via `workflow_dispatch`

**Workflow Dependency:** When you push to main, CI runs first. CD only runs if CI passes. This ensures you never deploy broken code.

This approach keeps all build/test/deploy logic in `mise.toml`, making it easier to test locally and maintain consistency between local and CI environments.

## Architecture

### Core Components

1. **PodcastDownloader** (`source/podcast_downloader.py`)
   - Downloads RSS feeds and parses podcast metadata
   - Downloads audio files from podcast episodes
   - Uses `feedparser` for RSS parsing and `httpx` for async HTTP requests
   - Returns tuple of (audio_bytes, FeedMetadata, EpisodeMetadata)

2. **Transcriber** (`source/transcriber.py`)
   - Transcribes audio using Cloudflare Workers AI Whisper API
   - **Key feature**: Automatically splits long audio into 60-second segments
   - Processes segments in parallel using `asyncio.gather()` with semaphore-controlled concurrency (max 3 concurrent requests)
   - Combines segments with adjusted timestamps (each segment offset by 60s × index)
   - Implements retry logic with exponential backoff for 429/5xx errors
   - Returns list of `WordTimestamp` objects with word-level timing

3. **AdvertDetector** (`source/advert_detector.py`)
   - Detects advertisement segments using LLMs via Pydantic AI
   - **OpenAIGPTAdvertDetector**: Uses OpenAI GPT models to identify ads
   - Works directly with `WordTimestamp` objects from transcription
   - Serializes individual words with precise timestamps for LLM analysis
   - Returns list of `AdvertSegment` objects with start/end times and descriptions
   - Supports custom API endpoints via `base_url` parameter

4. **AudioEditor** (`source/audio_editor.py`)
   - Removes advertisement segments from audio files
   - **PydubAudioEditor**: Implementation using pydub library
   - Takes audio bytes and list of `AdvertSegment` objects
   - Validates segments (no overlaps, within bounds, proper ordering)
   - Calculates "keep" segments (inverse of ads) and concatenates them
   - Returns cleaned audio as bytes in same format
   - Raises errors for invalid segments or if ads cover entire audio

5. **PodcastProcessor** (`source/main.py`)
   - Orchestrates the full pipeline: download → transcribe → detect ads → remove ads
   - Returns cleaned audio as bytes (ready for upload to S3 or file storage)
   - Displays statistics about original vs cleaned audio size

6. **Models** (`source/models.py`)
   - Pydantic models for type safety:
     - `WordTimestamp`: individual word with precise start/end times (from Transcriber)
     - `AdvertSegment`: ad segment with start/end times and description (from AdvertDetector)
     - `FeedMetadata`: podcast feed information
     - `EpisodeMetadata`: episode-specific information

### Data Flow

```
RSS Feed URL
    ↓
PodcastDownloader.download_latest_episode()
    ↓
Audio bytes + Metadata
    ↓
Transcriber.transcribe()
    ├─ split_audio() → List[bytes] (60s segments)
    ├─ transcribe_cloudflare_whisper_large_v3_turbo() × N (parallel)
    ├─ parse_transcription() × N
    └─ combine_transcriptions() → List[WordTimestamp]
    ↓
AdvertDetector.detect_advert_segments()
    └─ serialize_word_timestamps() → LLM analysis → List[AdvertSegment]
    ↓
AudioEditor.remove_segments()
    ├─ validate_segments()
    ├─ calculate_keep_segments() (inverse of ads)
    ├─ slice and concatenate audio
    └─ export to bytes → Cleaned audio bytes
```

### Testing Strategy

- **Unit tests**: Mock all HTTP requests using `respx` for httpx calls
- **E2E tests**: Marked with `@pytest.mark.e2e`, require real API credentials
- **Async testing**: Use `@pytest.mark.asyncio` for async functions
- **Mock `asyncio.sleep`** in retry tests to avoid delays: Use `@patch("asyncio.sleep", return_value=None)` when testing retry logic to prevent 5-15 second delays
- **Audio testing**: Use `AudioSegment.silent()` and `Sine().to_audio_segment()` from pydub to generate synthetic audio for unit tests (no real audio files needed)

### Important Constants

- `SEGMENT_LENGTH = 60`: Audio split into 60-second chunks for transcription
- `TIMEOUT = 240`: Transcription API timeout (4 minutes)
- `MAX_RETRIES = 5`: Number of retry attempts for failed API calls
- `RETRY_DELAY = 5`: Seconds to wait between retries
- `MAX_CONCURRENT_REQUESTS = 3`: Maximum concurrent API requests to prevent overwhelming the API

## Dependencies

- **uv**: Package manager (Python 3.13 required)
- **httpx**: Async HTTP client
- **feedparser**: RSS/Atom feed parsing
- **pydub**: Audio manipulation and splitting
- **pydantic-ai**: LLM framework for structured outputs
- **respx**: HTTP mocking for tests (httpx-compatible)
- **pytest-asyncio**: Async test support

