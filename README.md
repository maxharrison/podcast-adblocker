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

   Copy the outputted Secret ARN and add it to `samconfig.toml`:
   ```toml
   parameter_overrides = "SecretsArn=arn:aws:..."
   ```

3. Update podcast URLs in `template.yaml`:
   - Edit the EventBridge rules to add your podcast RSS feeds
   - See the example podcast rule and uncomment/modify as needed

4. Deploy the stack:
   ```bash
   mise run sam:deploy
   ```

#### Adding New Podcasts

```yaml
NewPodcastRule:
  Type: AWS::Events::Rule
  Properties:
    Name: podcast-adblocker-mypodcast
    ScheduleExpression: rate(1 day)
    Targets:
      - Arn: !GetAtt PodcastAdblockerFunction.Arn
        Input: |
          {"podcast_url": "https://example.com/feed.xml"}

NewPodcastRulePermission:
  Type: AWS::Lambda::Permission
  Properties:
    FunctionName: !Ref PodcastAdblockerFunction
    Action: lambda:InvokeFunction
    Principal: events.amazonaws.com
    SourceArn: !GetAtt NewPodcastRule.Arn
```

Then redeploy: `mise run sam:deploy`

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

Push to `main` → Tests run → SAM deploys (if tests pass)

The workflow:
1. Runs tests and type checking
2. Builds the SAM application (Docker container)
3. Deploys to AWS using SAM CLI

### Manual Deployment

```bash
mise run sam:deploy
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
