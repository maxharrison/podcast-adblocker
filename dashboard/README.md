# Dashboard

Streamlit dashboard for the Podcast Adblocker.

## Quick Start

```bash
# From repo root
mise run ui:install  # First time only
mise run ui:dev      # Run with mock data
```

Open http://localhost:8501

## Pages

- **Home** - Add podcasts, view recent episodes with audio players
- **Episode Detail** - View removed ad segments with individual audio players

## API Requirements

The dashboard expects a REST API with the following endpoints:

### `GET /stats`

Returns aggregate statistics.

```json
{
  "total_episodes": 42,
  "total_ads_removed": 156,
  "total_ad_time_seconds": 4230,
  "failures_today": 2
}
```

### `GET /podcasts`

Returns list of subscribed podcasts.

```json
[
  {
    "id": "the-daily",
    "title": "The Daily",
    "artwork_url": "https://...",
    "feed_url": "https://feeds.example.com/daily.xml",
    "episode_count": 12,
    "last_processed_at": "2026-01-17T10:30:00",
    "last_status": "completed"
  }
]
```

### `GET /episodes`

Returns list of episodes. Supports query params:
- `podcast_id` - Filter by podcast
- `status` - Filter by status (`completed`, `failed`, `processing`)
- `limit` - Max results (default 20)

```json
[
  {
    "id": "the-daily-ep-001",
    "podcast_id": "the-daily",
    "podcast_title": "The Daily",
    "podcast_artwork_url": "https://...",
    "title": "Episode Title",
    "status": "completed",
    "original_audio_url": "https://.../original.mp3",
    "cleaned_audio_url": "https://.../cleaned.mp3",
    "original_duration_seconds": 1800,
    "cleaned_duration_seconds": 1500,
    "total_ad_duration_seconds": 300,
    "ad_segment_count": 4,
    "processed_at": "2026-01-17T10:30:00",
    "error_message": null
  }
]
```

### `GET /episodes/{episode_id}`

Returns episode details including ad segments.

```json
{
  "id": "the-daily-ep-001",
  "podcast_id": "the-daily",
  "podcast_title": "The Daily",
  "podcast_artwork_url": "https://...",
  "title": "Episode Title",
  "status": "completed",
  "original_audio_url": "https://.../original.mp3",
  "cleaned_audio_url": "https://.../cleaned.mp3",
  "original_duration_seconds": 1800,
  "cleaned_duration_seconds": 1500,
  "total_ad_duration_seconds": 300,
  "ad_segment_count": 4,
  "ad_segments": [
    {
      "start_seconds": 60,
      "end_seconds": 120,
      "description": "Sponsor: Squarespace",
      "audio_url": "https://.../segment-1.mp3"
    }
  ],
  "processed_at": "2026-01-17T10:30:00",
  "error_message": null
}
```

### `POST /podcasts`

Add a new podcast subscription.

**Request:**
```json
{
  "feed_url": "https://feeds.example.com/podcast.xml"
}
```

**Response:**
```json
{
  "status": "added",
  "feed_url": "https://...",
  "message": "Podcast will be processed on next schedule"
}
```

### iTunes Search (client-side)

The dashboard calls the iTunes Search API directly (no backend needed):
```
GET https://itunes.apple.com/search?term={query}&media=podcast&limit=5
```

## Configuration

### Mock Mode (Development)

Mock mode is enabled when:
- `USE_MOCK_API=true` environment variable is set
- No `.streamlit/secrets.toml` exists

### Real API

Create `.streamlit/secrets.toml`:

```toml
api_base_url = "https://your-api-url"
api_key = "your-api-key"
```

All API requests include `?api_key={key}` query parameter.
