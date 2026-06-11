import os
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any

import boto3
from botocore.exceptions import ClientError

from .models import FeedMetadata, EpisodeMetadata, AdvertSegment


class EpisodeStatus(str, Enum):
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class EpisodeTracker:
    """Tracks podcast and episode processing status in DynamoDB."""

    def __init__(self, table_name: str | None = None):
        self.table_name = table_name or os.environ.get("DYNAMODB_TABLE_NAME")
        if not self.table_name:
            raise ValueError("DYNAMODB_TABLE_NAME environment variable is required")
        dynamodb: Any = boto3.resource("dynamodb")
        self.table: Any = dynamodb.Table(self.table_name)

    def _get_timestamp(self) -> str:
        """Get current UTC timestamp in ISO format."""
        return datetime.now(timezone.utc).isoformat()

    def register_podcast(self, feed_metadata: FeedMetadata, feed_url: str) -> None:
        """
        Register or update podcast metadata in DynamoDB.
        Creates or updates the podcast metadata item.
        """
        timestamp = self._get_timestamp()

        item = {
            "pk": f"PODCAST#{feed_metadata.guid}",
            "sk": "METADATA",
            "gsi1pk": "ALL_PODCASTS",
            "gsi1sk": timestamp,
            "feed_guid": feed_metadata.guid,
            "title": feed_metadata.title,
            "description": feed_metadata.description,
            "language": feed_metadata.language,
            "image_url": feed_metadata.image_url,
            "author": feed_metadata.author,
            "link": feed_metadata.link,
            "category": feed_metadata.category,
            "explicit": feed_metadata.explicit,
            "feed_url": feed_url,
            "updated_at": timestamp,
        }

        try:
            # Use update to preserve created_at if it exists
            self.table.update_item(
                Key={"pk": item["pk"], "sk": item["sk"]},
                UpdateExpression="""
                    SET gsi1pk = :gsi1pk,
                        gsi1sk = :gsi1sk,
                        feed_guid = :feed_guid,
                        title = :title,
                        description = :description,
                        #lang = :language,
                        image_url = :image_url,
                        author = :author,
                        link = :link,
                        category = :category,
                        explicit = :explicit,
                        feed_url = :feed_url,
                        updated_at = :updated_at,
                        created_at = if_not_exists(created_at, :created_at)
                """,
                ExpressionAttributeNames={
                    "#lang": "language",
                },
                ExpressionAttributeValues={
                    ":gsi1pk": item["gsi1pk"],
                    ":gsi1sk": item["gsi1sk"],
                    ":feed_guid": item["feed_guid"],
                    ":title": item["title"],
                    ":description": item["description"],
                    ":language": item["language"],
                    ":image_url": item["image_url"],
                    ":author": item["author"],
                    ":link": item["link"],
                    ":category": item["category"],
                    ":explicit": item["explicit"],
                    ":feed_url": item["feed_url"],
                    ":updated_at": timestamp,
                    ":created_at": timestamp,
                },
            )
            print(f"Registered podcast: {feed_metadata.title}")
        except ClientError as e:
            print(f"Error registering podcast: {e}")
            raise

    def start_episode_processing(
        self,
        feed_metadata: FeedMetadata,
        episode_metadata: EpisodeMetadata,
    ) -> None:
        """
        Mark an episode as started processing.
        Creates the episode item with PROCESSING status.
        """
        timestamp = self._get_timestamp()

        item = {
            "pk": f"PODCAST#{feed_metadata.guid}",
            "sk": f"EPISODE#{episode_metadata.guid}",
            "gsi1pk": f"STATUS#{EpisodeStatus.PROCESSING.value}",
            "gsi1sk": timestamp,
            "gsi2pk": "ALL_EPISODES",
            "gsi2sk": timestamp,
            "feed_guid": feed_metadata.guid,
            "episode_guid": episode_metadata.guid,
            "podcast_title": feed_metadata.title,
            "title": episode_metadata.title,
            "description": episode_metadata.description,
            "publish_date": episode_metadata.publish_date,
            "link": episode_metadata.link,
            "image_url": episode_metadata.image_url,
            "explicit": episode_metadata.explicit,
            "status": EpisodeStatus.PROCESSING.value,
            "started_at": timestamp,
            "updated_at": timestamp,
        }

        try:
            self.table.put_item(Item=item)
            print(f"Started processing episode: {episode_metadata.title}")
        except ClientError as e:
            print(f"Error starting episode processing: {e}")
            raise

    def complete_episode_processing(
        self,
        feed_metadata: FeedMetadata,
        episode_metadata: EpisodeMetadata,
        episode_url: str,
        ad_segments: list[AdvertSegment],
        original_duration_seconds: float,
        final_duration_seconds: float,
        ad_clip_urls: list[str] | None = None,
    ) -> None:
        """
        Mark an episode as completed.
        Updates the episode item with COMPLETED status and processing results.
        """
        timestamp = self._get_timestamp()

        ad_segments_data = [
            {
                "start_seconds": Decimal(str(seg.start_seconds)),
                "end_seconds": Decimal(str(seg.end_seconds)),
                "description": seg.description,
                "clip_url": ad_clip_urls[i]
                if ad_clip_urls and i < len(ad_clip_urls)
                else None,
            }
            for i, seg in enumerate(ad_segments)
        ]

        ads_removed_seconds = Decimal(
            str(sum(seg.end_seconds - seg.start_seconds for seg in ad_segments))
        )

        try:
            self.table.update_item(
                Key={
                    "pk": f"PODCAST#{feed_metadata.guid}",
                    "sk": f"EPISODE#{episode_metadata.guid}",
                },
                UpdateExpression="""
                    SET #status = :status,
                        gsi1pk = :gsi1pk,
                        gsi1sk = :gsi1sk,
                        episode_url = :episode_url,
                        ad_segments = :ad_segments,
                        ad_count = :ad_count,
                        ads_removed_seconds = :ads_removed_seconds,
                        original_duration_seconds = :original_duration_seconds,
                        final_duration_seconds = :final_duration_seconds,
                        completed_at = :completed_at,
                        updated_at = :updated_at
                """,
                ExpressionAttributeNames={
                    "#status": "status",
                },
                ExpressionAttributeValues={
                    ":status": EpisodeStatus.COMPLETED.value,
                    ":gsi1pk": f"STATUS#{EpisodeStatus.COMPLETED.value}",
                    ":gsi1sk": timestamp,
                    ":episode_url": episode_url,
                    ":ad_segments": ad_segments_data,
                    ":ad_count": len(ad_segments),
                    ":ads_removed_seconds": ads_removed_seconds,
                    ":original_duration_seconds": Decimal(
                        str(original_duration_seconds)
                    ),
                    ":final_duration_seconds": Decimal(str(final_duration_seconds)),
                    ":completed_at": timestamp,
                    ":updated_at": timestamp,
                },
            )
            print(f"Completed processing episode: {episode_metadata.title}")
        except ClientError as e:
            print(f"Error completing episode processing: {e}")
            raise

    def fail_episode_processing(
        self,
        feed_metadata: FeedMetadata,
        episode_metadata: EpisodeMetadata,
        error_message: str,
    ) -> None:
        """
        Mark an episode as failed.
        Updates the episode item with FAILED status and error message.
        """
        timestamp = self._get_timestamp()

        try:
            self.table.update_item(
                Key={
                    "pk": f"PODCAST#{feed_metadata.guid}",
                    "sk": f"EPISODE#{episode_metadata.guid}",
                },
                UpdateExpression="""
                    SET #status = :status,
                        gsi1pk = :gsi1pk,
                        gsi1sk = :gsi1sk,
                        error_message = :error_message,
                        failed_at = :failed_at,
                        updated_at = :updated_at
                """,
                ExpressionAttributeNames={
                    "#status": "status",
                },
                ExpressionAttributeValues={
                    ":status": EpisodeStatus.FAILED.value,
                    ":gsi1pk": f"STATUS#{EpisodeStatus.FAILED.value}",
                    ":gsi1sk": timestamp,
                    ":error_message": error_message,
                    ":failed_at": timestamp,
                    ":updated_at": timestamp,
                },
            )
            print(f"Failed processing episode: {episode_metadata.title}")
        except ClientError as e:
            print(f"Error marking episode as failed: {e}")
            raise
