# Podcast Adblocker — Refactor Plan

## Goal

Strip the AWS Lambda/SAM stack and run the pipeline on Max's NixOS home server. Keep what works, drop what's complexity-for-cloud-deployment.

## What changes

### Drop

- **AWS Lambda + SAM + ECR + EventBridge** → systemd timer (NixOS module)
- **DynamoDB** (with GSIs, status-timestamp index, dual pk/sk schema) → **SQLite** file on disk
- **Secrets Manager + `config.py` retrieval logic** → **sops-nix** (already in the `~/server` repo)
- **FastAPI + Mangum + `?api_key=` auth + Function URL** → drop or shrink (decision pending)
- **Cloudflare Whisper API for transcription** → **local Parakeet TDT + MMS forced alignment**
- `lambda_handler.py`, `template.yaml`, SAM mise tasks, `boto3`, `mangum`, half of `db_tracker.py`

### Keep

- **Cloudflare R2** for storage + public RSS hosting — free egress, public URLs, no reason to self-host
- **Ad detection** (`advert_detector.py`, Pydantic AI + OpenAI via Cloudflare AI Gateway)
- **Audio editing** (`audio_editor.py`, pydub)
- **RSS generation** (`feed_exporter.py`)
- `mise` + `uv` + `ruff` + `basedpyright` tooling

## Key decisions

### Transcription: Parakeet TDT 0.6b v2 + MMS forced alignment

**Model: `nvidia/parakeet-tdt-0.6b-v2`** via the `onnx-asr` Python package.

- 40x realtime on Apple Silicon CPU (~12 min audio processed in 18s)
- 7.3% WER on the FT News Briefing test fixture
- Pure ONNX, ~600MB, no PyTorch needed at inference time
- **Stay on v2, not v3** — v3 is multilingual and slightly worse on English (6.05% → 6.32% Open ASR WER). 1.1B variants have no first-class ONNX export, marginal gains.

**Alignment: `ctc-forced-aligner` with MMS-300m (default model).**

- Parakeet's native TDT timestamps have inherent emission delay + jitter (a transducer-architecture limitation, not a bug). Locally fine, globally drifty by ±1s.
- MMS forced alignment re-aligns words against audio with **±50–100ms** accuracy.
- Beats the larger English-specific models (wav2vec2-large-960h, HuBERT-large) on every timing metric — and 5x faster — because MMS was specifically trained for forced alignment, while the others are general ASR models being repurposed.

**Combined pipeline: ~10x realtime** → 2hr podcast in ~12 min on the MacBook, ~25–40 min on the 8GB home server.

### Runner: `onnx-asr` (not `sherpa-onnx`)

Cleaner Python API, same speed, automatic HuggingFace model resolution. `sherpa-onnx` was tried first; both work, but `onnx-asr` is more ergonomic for our narrow use case.

### Storage: SQLite (not DynamoDB)

Single writer, tiny dataset, runs locally. ~50 lines of code replaces the dual-key + GSI schema. No reason for a NoSQL store on a home server.

### Cloudflare R2 stays

Free egress, public URLs for the RSS feed, no reason to self-host audio when this is already solved and free at our scale.

### Secrets: sops-nix

Already the pattern in the `~/server` repo. The Lambda Secrets Manager retrieval logic disappears entirely.

## Decisions still open

1. **API/dashboard**: drop entirely / read-only behind Caddy + pocket-id / keep current behaviour
2. **How to add podcasts**: declarative in the Nix module / CLI subcommand on the server / keep the `POST /podcasts` endpoint
3. **Repo structure**: refactor this repo in place / move into `~/server` as a `modules/podcast-adblocker/` directory

## Proposed file layout (post-refactor)

```
src/
├── main.py            # orchestration + CLI entrypoint
├── downloader.py      # RSS + audio (mostly unchanged)
├── transcriber.py     # NEW: Parakeet + MMS pipeline
├── advert_detector.py # unchanged
├── audio_editor.py    # unchanged
├── feed_exporter.py   # R2 + RSS (unchanged)
├── db.py              # SQLite, ~50 lines (replaces db_tracker.py)
└── config.py          # plain os.environ (no Secrets Manager)

# Deletes: lambda_handler.py, api.py (maybe), template.yaml,
#          SAM tasks, boto3, mangum, half of db_tracker.py

modules/podcast-adblocker/  (in ~/server)
├── default.nix        # NixOS module
├── timer.nix          # systemd timer (hourly)
└── sops.nix           # secrets wiring
```

## Benchmark numbers

On `tests/fixtures/ft-news-briefing.mp3` (12 min, English news podcast):

| Pipeline | RTF | WER | Word timing (vs Whisper reference) |
|---|---|---|---|
| Cloudflare Whisper API (current) | ~realtime, parallel | unknown | reference signal |
| **Parakeet+MMS (proposed)** | **10x RT** | **7.3%** | **median +80ms, 89% within ±200ms** |
| faster-whisper distil-large-v3 (rejected) | 5.8x RT | 7.6% | 94% within ±200ms |
| faster-whisper small.en (rejected) | 8.6x RT | 8.8% | 92% within ±200ms |
| Raw Parakeet TDT timestamps (rejected) | 40x RT | 7.3% | 5% within ±500ms (drift) |

### Alignment model bake-off (with Parakeet's transcript)

| Aligner | Time | start ±0.2s | start ±0.1s | start ±0.05s | end ±0.2s | end ±0.05s |
|---|---|---|---|---|---|---|
| **MMS-300m (ONNX)** | **51s** | **89.1%** | **65.1%** | **35.9%** | 97.6% | **54.1%** |
| wav2vec2-large-960h | 270s | 82.4% | 44.6% | 17.3% | 95.5% | 36.4% |
| HuBERT-large | 275s | 87.9% | 56.1% | 27.0% | 97.9% | 47.6% |

MMS wins on every metric *and* is 5× faster.

## Caveat on the benchmarks

The "expected" JSON used as ground truth was generated by Cloudflare's Whisper Large v3 endpoint. So the numbers above measure *agreement with Whisper*, not *absolute timestamp accuracy*. Whisper is known to time word starts slightly early (~50–100ms) due to attention-based DTW — and all three CTC aligners (MMS, wav2vec2, HuBERT) independently agree on roughly the same +80–100ms offset against the Whisper reference, which is strong evidence that **Whisper is the one with the bias, not the CTC family.**

A hand-annotated 30s micro-fixture (e.g. in Audacity, marking word boundaries to ±10ms) would give defensible absolute numbers. Worth doing once before committing to the final implementation if hard numbers are needed.
