# Podcast Adblocker

A Python application that downloads podcast episodes, transcribes them using Cloudflare's Whisper API, detects advertisements using LLMs, and removes them automatically. Processed episodes are uploaded to Cloudflare R2 with a clean RSS feed.

## Features

- Downloads podcast episodes from RSS feeds
- Transcribes audio using Cloudflare Workers AI (Whisper)
- Detects advertisement segments using OpenAI GPT
- Removes ads from audio files
- Uploads cleaned episodes to Cloudflare R2
- Generates and maintains RSS feeds for cleaned podcasts
- Event-driven architecture for scheduled podcast processing
- Auto-detects podcast names from RSS feed metadata

## Setup

### 1. Install Mise

```bash
curl https://mise.run | sh
```

Then activate it in your shell:
```bash
# For bash
echo 'eval "$(~/.local/bin/mise activate bash)"' >> ~/.bashrc
source ~/.bashrc

# For zsh
echo 'eval "$(~/.local/bin/mise activate zsh)"' >> ~/.zshrc
source ~/.zshrc
```

### 2. Install Dependencies

Mise will automatically install Python 3.13 and uv, then install project dependencies:

```bash
mise install
mise run install
```

### 3. Configure Environment Variables

Create a `.env` file with the following variables:

```bash
# Cloudflare Workers AI (for transcription)
CLOUDFLARE_ACCOUNT_ID=your_account_id
CLOUDFLARE_API_TOKEN=your_api_token

# OpenAI (for ad detection)
OPENAI_API_KEY=your_openai_key
OPENAI_BASE_URL=https://gateway.ai.cloudflare.com/v1/YOUR_ACCOUNT_ID/podcast-adblocker/openai

# Cloudflare R2 Storage
S3_ENDPOINT=https://YOUR_ACCOUNT_ID.r2.cloudflarestorage.com
S3_ACCESS_KEY_ID=your_access_key
S3_SECRET_ACCESS_KEY=your_secret_key
S3_BUCKET_NAME=your_bucket_name
S3_PUBLIC_URL=https://your-public-url.r2.dev
```

### 4. Set Up EventBridge Scheduling (for AWS deployment)

For each podcast you want to process, create an EventBridge rule:

1. Go to Amazon EventBridge > Rules
2. Create a new rule with a schedule (e.g., `rate(1 day)`)
3. Set target to your Lambda function
4. Configure constant JSON input:
   ```json
   {
     "podcast_url": "https://example.com/podcast-feed.xml"
   }
   ```
5. Repeat for each podcast

**Note:** Podcast names are automatically detected from the RSS feed metadata - no manual configuration needed!

## Running Locally

### Option 1: Direct Python Execution

```bash
PODCAST_URL=https://example.com/podcast-feed.xml mise run run
```

### Option 2: Podman (Lambda Container)

Test the Lambda container locally:

```bash
PODCAST_URL=https://example.com/podcast-feed.xml mise run container:run
```

This will automatically:
1. Build the image
2. Start the container
3. Wait for it to be ready
4. Invoke the Lambda function with the provided podcast URL
5. Display the results
6. Stop and clean up the container

## Available Tasks

View all available tasks:
```bash
mise tasks
```

Common tasks:
```bash
mise run install        # Install dependencies
mise run test           # Run tests (excluding e2e)
mise run test:all       # Run all tests including e2e
mise run e2e            # Run e2e tests only
mise run lint           # Lint and format code
mise run typecheck      # Type check with basedpyright
mise run check          # Run both lint and typecheck
```

## Testing

```bash
# Run all tests (excluding e2e)
mise run test

# Run with e2e tests (requires API credentials)
mise run test:all

# Run specific test file
uv run pytest tests/test_transcriber.py
```

## Deployment

The application deploys to AWS Lambda using a container. All deployment logic is defined in Mise tasks.

### GitHub Actions (Automated)

1. **Configure GitHub Secrets:**
   - `AWS_ACCESS_KEY_ID`
   - `AWS_SECRET_ACCESS_KEY`

2. **Configure Lambda Settings:**
   - **Timeout**: Set to 15 minutes (900 seconds) - the maximum allowed for Lambda
   - **Memory**: Recommend at least 2048 MB (more memory = faster processing)
   - **Environment Variables**: All variables from `.env` file

3. **Deploy:**
   - Push to `main` branch: CI runs first, then CD runs automatically if CI passes
   - Or trigger CD workflow manually via GitHub Actions UI
   - Deployment workflow runs `mise run deploy`

### Manual Deployment

You can also deploy manually from your local machine:

```bash
# Set environment variables
export IMAGE_TAG=main
export ECR_REGISTRY=437841102901.dkr.ecr.eu-west-2.amazonaws.com
export ECR_REPOSITORY=podcast-adblocker
export LAMBDA_FUNCTION_NAME=podcast-adblocker

# Ensure AWS credentials are configured
aws configure

# Login to ECR
aws ecr get-login-password --region eu-west-2 | \
  docker login --username AWS --password-stdin $ECR_REGISTRY

# Deploy (builds, tags, pushes, and updates Lambda)
mise run deploy
```

Individual deployment steps:
```bash
mise run deploy:build          # Build Docker image
mise run deploy:tag             # Tag for ECR
mise run deploy:push            # Push to ECR
mise run deploy:update-lambda   # Update Lambda function
```

## Architecture

```
EventBridge Schedule → Lambda Invocation
    ↓
Receive podcast_url from event
    ↓
Download RSS Feed → Extract podcast name from metadata
    ↓
Download Latest Episode
    ↓
Transcribe Audio (Cloudflare Whisper - 60s segments, parallel processing)
    ↓
Detect Ads (OpenAI GPT with word-level timestamps)
    ↓
Remove Ad Segments (Pydub)
    ↓
Upload to R2 → Update RSS Feed
```

**Event Payload:**
```json
{
  "podcast_url": "https://example.com/podcast-feed.xml"
}
```

**Benefits:**
- Each podcast processes independently (better failure isolation)
- Flexible per-podcast scheduling
- Easy to add/remove podcasts (just create/delete EventBridge rules)
- Automatic podcast name detection

## Project Structure

- `src/main.py` - Main orchestration and podcast processing
- `src/podcast_downloader.py` - Downloads RSS feeds and audio files
- `src/transcriber.py` - Transcribes audio using Cloudflare Workers AI
- `src/advert_detector.py` - Detects ads using LLMs
- `src/audio_editor.py` - Removes ad segments from audio
- `src/feed_exporter.py` - Uploads to R2 and manages RSS feeds
- `src/models.py` - Pydantic models for type safety
- `src/lambda_handler.py` - AWS Lambda entry point

## License

MIT
