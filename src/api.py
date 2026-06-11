"""
FastAPI application for the Podcast Adblocker Dashboard and Processing API.

This module provides:
- Dashboard endpoints for monitoring podcast processing
- POST /process endpoint for processing all podcasts (called by EventBridge)
- POST /podcasts endpoint for adding new podcasts to DynamoDB
"""

import json
import os
from functools import lru_cache
from typing import Annotated

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError
from fastapi import Depends, FastAPI, HTTPException, Query, status
from pydantic import BaseModel


# ============================================================================
# Pydantic Models
# ============================================================================


class HealthResponse(BaseModel):
    status: str
    version: str = "1.0.0"


class AdvertSegmentResponse(BaseModel):
    start_seconds: float
    end_seconds: float
    description: str
    clip_url: str | None = None


class PodcastResponse(BaseModel):
    feed_guid: str
    title: str
    description: str
    language: str
    image_url: str
    author: str
    link: str
    category: str
    explicit: str
    feed_url: str
    created_at: str
    updated_at: str


class PodcastListResponse(BaseModel):
    podcasts: list[PodcastResponse]
    count: int


class EpisodeResponse(BaseModel):
    feed_guid: str
    episode_guid: str
    podcast_title: str
    title: str
    description: str
    publish_date: str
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


class PodcastCreateRequest(BaseModel):
    feed_url: str


class PodcastCreateResponse(BaseModel):
    message: str
    feed_url: str


# ============================================================================
# Dependencies
# ============================================================================


@lru_cache(maxsize=1)
def get_secrets() -> dict[str, str]:
    """Retrieve secrets from AWS Secrets Manager or environment variables."""
    secrets_arn = os.environ.get("SECRETS_ARN")

    # Fallback to environment variables for local development
    if not secrets_arn:
        return {
            "API_KEY": os.environ.get("API_KEY", ""),
        }

    try:
        client = boto3.client("secretsmanager")
        response = client.get_secret_value(SecretId=secrets_arn)  # type: ignore[attr-defined]
        return json.loads(response["SecretString"])
    except ClientError as e:
        raise RuntimeError(f"Failed to retrieve secrets: {e}") from e


def get_api_key() -> str:
    """Get the API key from secrets."""
    secrets = get_secrets()
    api_key = secrets.get("API_KEY")
    if not api_key:
        raise ValueError("API_KEY not found in secrets")
    return api_key


def get_dynamodb_table_name() -> str:
    """Get the DynamoDB table name from environment variable."""
    table_name = os.environ.get("DYNAMODB_TABLE_NAME")
    if not table_name:
        raise ValueError("DYNAMODB_TABLE_NAME environment variable is required")
    return table_name


@lru_cache(maxsize=1)
def get_dynamodb_table():
    """Get DynamoDB table resource (cached)."""
    dynamodb = boto3.resource("dynamodb")
    return dynamodb.Table(get_dynamodb_table_name())  # type: ignore[attr-defined]


def verify_api_key(api_key: Annotated[str | None, Query()] = None) -> str:
    """Verify the API key from query parameter."""
    expected_key = get_api_key()
    if not api_key or api_key != expected_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )
    return api_key


# Dependency types
ApiKeyDep = Annotated[str, Depends(verify_api_key)]


class DynamoDBClient:
    """DynamoDB client for dashboard API queries."""

    def __init__(self):
        self.table = get_dynamodb_table()

    def get_all_podcasts(self) -> list[dict]:
        """Get all registered podcasts."""
        response = self.table.query(
            IndexName="StatusTimestampIndex",
            KeyConditionExpression=Key("gsi1pk").eq("ALL_PODCASTS"),
            ScanIndexForward=False,  # Most recent first
        )
        return response.get("Items", [])

    def get_podcast(self, feed_guid: str) -> dict | None:
        """Get a single podcast by feed GUID."""
        response = self.table.get_item(
            Key={"pk": f"PODCAST#{feed_guid}", "sk": "METADATA"}
        )
        return response.get("Item")

    def get_episodes(
        self,
        status: str | None = None,
        feed_guid: str | None = None,
        limit: int = 50,
    ) -> list[dict]:
        """
        Get episodes with optional filters.

        Args:
            status: Filter by status (processing, completed, failed)
            feed_guid: Filter by podcast feed GUID
            limit: Maximum number of episodes to return
        """
        if feed_guid:
            # Query episodes for a specific podcast
            response = self.table.query(
                KeyConditionExpression=Key("pk").eq(f"PODCAST#{feed_guid}")
                & Key("sk").begins_with("EPISODE#"),
                ScanIndexForward=False,
                Limit=limit,
            )
        elif status:
            # Query by status using GSI
            response = self.table.query(
                IndexName="StatusTimestampIndex",
                KeyConditionExpression=Key("gsi1pk").eq(f"STATUS#{status}"),
                ScanIndexForward=False,
                Limit=limit,
            )
        else:
            # Get all recent episodes
            response = self.table.query(
                IndexName="AllEpisodesIndex",
                KeyConditionExpression=Key("gsi2pk").eq("ALL_EPISODES"),
                ScanIndexForward=False,
                Limit=limit,
            )
        return response.get("Items", [])

    def get_episode(self, feed_guid: str, episode_guid: str) -> dict | None:
        """Get a single episode by feed GUID and episode GUID."""
        response = self.table.get_item(
            Key={"pk": f"PODCAST#{feed_guid}", "sk": f"EPISODE#{episode_guid}"}
        )
        return response.get("Item")

    def get_stats(self) -> dict:
        """Get aggregate statistics."""
        # Get all podcasts count
        podcasts = self.get_all_podcasts()
        total_podcasts = len(podcasts)

        # Get episode counts by status
        completed = self.table.query(
            IndexName="StatusTimestampIndex",
            KeyConditionExpression=Key("gsi1pk").eq("STATUS#completed"),
            Select="COUNT",
        )
        failed = self.table.query(
            IndexName="StatusTimestampIndex",
            KeyConditionExpression=Key("gsi1pk").eq("STATUS#failed"),
            Select="COUNT",
        )
        processing = self.table.query(
            IndexName="StatusTimestampIndex",
            KeyConditionExpression=Key("gsi1pk").eq("STATUS#processing"),
            Select="COUNT",
        )

        completed_count = completed.get("Count", 0)
        failed_count = failed.get("Count", 0)
        processing_count = processing.get("Count", 0)

        # Get all completed episodes to calculate ad stats
        completed_episodes = self.get_episodes(status="completed", limit=1000)
        total_ads_removed = sum(ep.get("ad_count", 0) or 0 for ep in completed_episodes)
        total_ads_removed_seconds = sum(
            ep.get("ads_removed_seconds", 0) or 0 for ep in completed_episodes
        )

        return {
            "total_podcasts": total_podcasts,
            "total_episodes": completed_count + failed_count + processing_count,
            "completed_episodes": completed_count,
            "failed_episodes": failed_count,
            "processing_episodes": processing_count,
            "total_ads_removed": total_ads_removed,
            "total_ads_removed_seconds": total_ads_removed_seconds,
        }

    def add_podcast_subscription(self, feed_url: str) -> None:
        """
        Add a podcast subscription (feed URL only).

        The actual podcast metadata will be populated when the processor runs.
        This just stores the feed URL so the /process endpoint knows to process it.
        """
        from datetime import datetime, timezone

        timestamp = datetime.now(timezone.utc).isoformat()

        # Create a subscription record with feed_url as the identifier
        # Use a hash of the feed_url as the guid since we don't have the actual feed guid yet
        import hashlib

        feed_url_hash = hashlib.sha256(feed_url.encode()).hexdigest()[:16]

        self.table.put_item(
            Item={
                "pk": f"SUBSCRIPTION#{feed_url_hash}",
                "sk": "METADATA",
                "gsi1pk": "ALL_SUBSCRIPTIONS",
                "gsi1sk": timestamp,
                "feed_url": feed_url,
                "created_at": timestamp,
                "updated_at": timestamp,
            }
        )

    def get_all_subscriptions(self) -> list[dict]:
        """Get all podcast subscriptions (feed URLs to process)."""
        response = self.table.query(
            IndexName="StatusTimestampIndex",
            KeyConditionExpression=Key("gsi1pk").eq("ALL_SUBSCRIPTIONS"),
            ScanIndexForward=False,
        )
        return response.get("Items", [])

    def delete_podcast(self, feed_guid: str) -> bool:
        """
        Delete a podcast and all its episodes from DynamoDB.

        Args:
            feed_guid: The podcast's feed GUID

        Returns:
            True if podcast was deleted, False if not found
        """
        # First check if podcast exists
        podcast = self.get_podcast(feed_guid)
        if not podcast:
            return False

        # Get all episodes for this podcast
        episodes = self.get_episodes(feed_guid=feed_guid, limit=1000)

        # Delete all episodes
        for episode in episodes:
            self.table.delete_item(
                Key={
                    "pk": f"PODCAST#{feed_guid}",
                    "sk": f"EPISODE#{episode['episode_guid']}",
                }
            )

        # Delete the podcast metadata
        self.table.delete_item(Key={"pk": f"PODCAST#{feed_guid}", "sk": "METADATA"})

        return True


def get_db_client() -> DynamoDBClient:
    """Dependency to get DynamoDB client."""
    return DynamoDBClient()


DbClientDep = Annotated[DynamoDBClient, Depends(get_db_client)]


# ============================================================================
# FastAPI Application
# ============================================================================


app = FastAPI(
    title="Podcast Adblocker API",
    description="API for podcast ad removal processing and monitoring",
    version="1.0.0",
)


@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Health check endpoint (no auth required)."""
    return HealthResponse(status="healthy")


@app.get("/stats", response_model=StatsResponse)
async def get_stats(_: ApiKeyDep, db: DbClientDep) -> StatsResponse:
    """Get aggregate statistics about podcast processing."""
    stats = db.get_stats()
    return StatsResponse(**stats)


@app.get("/podcasts", response_model=PodcastListResponse)
async def list_podcasts(_: ApiKeyDep, db: DbClientDep) -> PodcastListResponse:
    """List all subscribed podcasts."""
    podcasts = db.get_all_podcasts()
    podcast_responses = [
        PodcastResponse(
            feed_guid=p["feed_guid"],
            title=p["title"],
            description=p["description"],
            language=p["language"],
            image_url=p["image_url"],
            author=p["author"],
            link=p["link"],
            category=p["category"],
            explicit=p["explicit"],
            feed_url=p["feed_url"],
            created_at=p["created_at"],
            updated_at=p["updated_at"],
        )
        for p in podcasts
    ]
    return PodcastListResponse(podcasts=podcast_responses, count=len(podcast_responses))


@app.post(
    "/podcasts",
    response_model=PodcastCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_podcast(
    _: ApiKeyDep,
    db: DbClientDep,
    request: PodcastCreateRequest,
) -> PodcastCreateResponse:
    """
    Add a new podcast subscription.

    This registers the feed URL for processing. The actual podcast metadata
    will be populated when the processor first processes this feed.
    """
    db.add_podcast_subscription(request.feed_url)
    return PodcastCreateResponse(
        message="Podcast subscription added. It will be processed on the next hourly run.",
        feed_url=request.feed_url,
    )


class PodcastDeleteResponse(BaseModel):
    message: str
    feed_guid: str


@app.delete(
    "/podcasts/{feed_guid}",
    response_model=PodcastDeleteResponse,
)
async def delete_podcast(
    _: ApiKeyDep,
    db: DbClientDep,
    feed_guid: str,
) -> PodcastDeleteResponse:
    """
    Delete a podcast and all its episodes.

    This removes the podcast metadata and all associated episodes from DynamoDB.
    Note: This does not delete the files from S3/R2 storage.
    """
    deleted = db.delete_podcast(feed_guid)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Podcast not found: {feed_guid}",
        )
    return PodcastDeleteResponse(
        message="Podcast and all episodes deleted successfully.",
        feed_guid=feed_guid,
    )


@app.get("/episodes", response_model=EpisodeListResponse)
async def list_episodes(
    _: ApiKeyDep,
    db: DbClientDep,
    status: str | None = None,
    podcast_id: str | None = None,
    limit: int = 50,
) -> EpisodeListResponse:
    """
    List episodes with optional filters.

    Args:
        status: Filter by status (processing, completed, failed)
        podcast_id: Filter by podcast feed GUID
        limit: Maximum number of episodes to return (default 50)
    """
    episodes = db.get_episodes(status=status, feed_guid=podcast_id, limit=limit)
    episode_responses = [
        EpisodeResponse(
            feed_guid=ep["feed_guid"],
            episode_guid=ep["episode_guid"],
            podcast_title=ep["podcast_title"],
            title=ep["title"],
            description=ep["description"],
            publish_date=ep["publish_date"],
            link=ep.get("link"),
            image_url=ep.get("image_url"),
            explicit=ep.get("explicit"),
            status=ep["status"],
            started_at=ep["started_at"],
            updated_at=ep["updated_at"],
            completed_at=ep.get("completed_at"),
            failed_at=ep.get("failed_at"),
            episode_url=ep.get("episode_url"),
            error_message=ep.get("error_message"),
            ad_count=ep.get("ad_count"),
            ads_removed_seconds=ep.get("ads_removed_seconds"),
            original_duration_seconds=ep.get("original_duration_seconds"),
            final_duration_seconds=ep.get("final_duration_seconds"),
        )
        for ep in episodes
    ]
    return EpisodeListResponse(episodes=episode_responses, count=len(episode_responses))


@app.get("/episodes/{feed_guid}/{episode_guid}", response_model=EpisodeDetailResponse)
async def get_episode(
    _: ApiKeyDep,
    db: DbClientDep,
    feed_guid: str,
    episode_guid: str,
) -> EpisodeDetailResponse:
    """Get detailed episode information including ad segments."""
    episode = db.get_episode(feed_guid, episode_guid)
    if not episode:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Episode not found: {feed_guid}/{episode_guid}",
        )

    ad_segments = None
    if episode.get("ad_segments"):
        ad_segments = [
            AdvertSegmentResponse(
                start_seconds=seg["start_seconds"],
                end_seconds=seg["end_seconds"],
                description=seg["description"],
                clip_url=seg.get("clip_url"),
            )
            for seg in episode["ad_segments"]
        ]

    return EpisodeDetailResponse(
        feed_guid=episode["feed_guid"],
        episode_guid=episode["episode_guid"],
        podcast_title=episode["podcast_title"],
        title=episode["title"],
        description=episode["description"],
        publish_date=episode["publish_date"],
        link=episode.get("link"),
        image_url=episode.get("image_url"),
        explicit=episode.get("explicit"),
        status=episode["status"],
        started_at=episode["started_at"],
        updated_at=episode["updated_at"],
        completed_at=episode.get("completed_at"),
        failed_at=episode.get("failed_at"),
        episode_url=episode.get("episode_url"),
        error_message=episode.get("error_message"),
        ad_count=episode.get("ad_count"),
        ads_removed_seconds=episode.get("ads_removed_seconds"),
        original_duration_seconds=episode.get("original_duration_seconds"),
        final_duration_seconds=episode.get("final_duration_seconds"),
        ad_segments=ad_segments,
    )
