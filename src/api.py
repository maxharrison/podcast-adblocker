import json
import os

from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel

from .db import EpisodeTracker


class HealthResponse(BaseModel):
    status: str
    version: str = "1.0.0"


class AdvertSegmentResponse(BaseModel):
    start_seconds: float
    end_seconds: float
    description: str


class PodcastResponse(BaseModel):
    feed_guid: str
    title: str | None = None
    description: str | None = None
    language: str | None = None
    image_url: str | None = None
    author: str | None = None
    link: str | None = None
    category: str | None = None
    explicit: str | None = None
    feed_url: str
    created_at: str
    updated_at: str


class PodcastListResponse(BaseModel):
    podcasts: list[PodcastResponse]
    count: int


class EpisodeResponse(BaseModel):
    feed_guid: str
    episode_guid: str
    podcast_title: str | None = None
    title: str | None = None
    description: str | None = None
    publish_date: str | None = None
    link: str | None = None
    image_url: str | None = None
    explicit: str | None = None
    status: str
    started_at: str
    updated_at: str
    completed_at: str | None = None
    failed_at: str | None = None
    episode_url: str | None = None
    error_message: str | None = None
    ad_count: int | None = None
    ads_removed_seconds: float | None = None
    original_duration_seconds: float | None = None
    final_duration_seconds: float | None = None


class EpisodeDetailResponse(EpisodeResponse):
    ad_segments: list[AdvertSegmentResponse] | None = None


class EpisodeListResponse(BaseModel):
    episodes: list[EpisodeResponse]
    count: int


class StatsResponse(BaseModel):
    total_podcasts: int
    total_episodes: int
    completed_episodes: int
    failed_episodes: int
    processing_episodes: int
    total_ads_removed: int
    total_ads_removed_seconds: float


def get_db() -> EpisodeTracker:
    db_path = os.environ.get("DB_PATH", "podcast-adblocker.db")
    return EpisodeTracker(db_path)


app = FastAPI(
    title="Podcast Adblocker API",
    description="Read-only API for podcast ad removal monitoring",
    version="1.0.0",
)


@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    return HealthResponse(status="healthy")


@app.get("/stats", response_model=StatsResponse)
async def get_stats() -> StatsResponse:
    return StatsResponse(**get_db().get_stats())


@app.get("/podcasts", response_model=PodcastListResponse)
async def list_podcasts() -> PodcastListResponse:
    podcasts = get_db().get_podcasts()
    return PodcastListResponse(
        podcasts=[PodcastResponse(**p) for p in podcasts],
        count=len(podcasts),
    )


@app.get("/episodes", response_model=EpisodeListResponse)
async def list_episodes(
    status: str | None = None,
    podcast_id: str | None = None,
    limit: int = 50,
) -> EpisodeListResponse:
    episodes = get_db().get_episodes(status=status, feed_guid=podcast_id, limit=limit)
    return EpisodeListResponse(
        episodes=[EpisodeResponse(**ep) for ep in episodes],
        count=len(episodes),
    )


@app.get("/episodes/{feed_guid}/{episode_guid}", response_model=EpisodeDetailResponse)
async def get_episode(feed_guid: str, episode_guid: str) -> EpisodeDetailResponse:
    episode = get_db().get_episode(feed_guid, episode_guid)
    if not episode:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Episode not found: {feed_guid}/{episode_guid}",
        )

    ad_segments = None
    raw = episode.get("ad_segments")
    if raw:
        segs = json.loads(raw) if isinstance(raw, str) else raw
        ad_segments = [AdvertSegmentResponse(**s) for s in segs]

    return EpisodeDetailResponse.model_validate({**episode, "ad_segments": ad_segments})
