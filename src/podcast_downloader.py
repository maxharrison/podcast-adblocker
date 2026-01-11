import httpx
import feedparser
import hashlib
from typing import Tuple
from .models import FeedMetadata, EpisodeMetadata


class PodcastDownloader:
    async def download_audio(self, audio_url: str, timeout=30) -> Tuple[bytes, float]:
        headers = {"User-Agent": "curl/7.85.0"}
        timeout = httpx.Timeout(timeout, connect=10.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(
                audio_url, headers=headers, follow_redirects=True
            )
            print(f"Audio download response status: {response.status_code}")
            if response.status_code != 200:
                raise Exception(f"Failed to download audio: {response.status_code}")
            audio_buffer = response.content
        size_mb = len(audio_buffer) / (1024 * 1024)
        return audio_buffer, size_mb

    async def download_feed(self, url: str, timeout=30) -> feedparser.FeedParserDict:
        headers = {"User-Agent": "curl/7.85.0"}
        timeout = httpx.Timeout(timeout, connect=10.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(url, headers=headers, follow_redirects=True)
            if response.status_code != 200:
                raise Exception(f"Failed to download feed: {response.status_code}")
            xml_content = response.text
        feed = feedparser.parse(xml_content)
        return feed

    async def get_latest_episode_metadata(
        self, url: str
    ) -> Tuple[FeedMetadata, EpisodeMetadata, str]:
        """
        Fetch RSS feed and extract metadata for latest episode WITHOUT downloading audio.

        Args:
            url: RSS feed URL

        Returns:
            Tuple of (FeedMetadata, EpisodeMetadata, audio_url)
        """
        feed = await self.download_feed(url)

        if not feed.entries:
            raise ValueError("No episodes found in the feed")

        latest_episode = feed.entries[0]

        if not hasattr(latest_episode, "enclosures") or not latest_episode.enclosures:
            raise ValueError("No audio URL found in the latest episode")

        audio_url = latest_episode.enclosures[0].get(
            "url"
        ) or latest_episode.enclosures[0].get("href")

        if not audio_url or not isinstance(audio_url, str):
            raise ValueError("No audio URL found in the latest episode")

        feed_guid = self._generate_guid_from_url(url)

        feed_metadata = FeedMetadata(
            title=self._safe_get_str(feed.feed, "title", "Unknown Podcast"),
            description=self._safe_get_str(feed.feed, "description", ""),
            language=self._safe_get_str(feed.feed, "language", "en"),
            image_url=self._extract_image_url(feed.feed),
            author=self._safe_get_str(feed.feed, "author", "Unknown"),
            guid=feed_guid,
            link=self._safe_get_str(feed.feed, "link", "").rstrip("/"),
            category=self._extract_itunes_category(feed.feed),
            explicit=self._safe_get_str(feed.feed, "itunes_explicit", "no"),
        )

        episode_metadata = EpisodeMetadata(
            title=self._safe_get_str(latest_episode, "title", "Unknown Episode"),
            guid=self._safe_get_str(latest_episode, "id")
            or self._safe_get_str(latest_episode, "guid", ""),
            publish_date=self._safe_get_str(latest_episode, "published", ""),
            description=self._safe_get_str(latest_episode, "description", ""),
            link=self._safe_get_str(latest_episode, "link") or None,
            image_url=self._extract_image_url(latest_episode),
            explicit=self._safe_get_str(latest_episode, "itunes_explicit") or None,
        )

        return feed_metadata, episode_metadata, audio_url

    async def download_latest_episode(
        self, url: str
    ) -> Tuple[bytes, FeedMetadata, EpisodeMetadata]:
        """
        Download latest episode INCLUDING audio.

        Args:
            url: RSS feed URL

        Returns:
            Tuple of (audio_bytes, FeedMetadata, EpisodeMetadata)
        """
        (
            feed_metadata,
            episode_metadata,
            audio_url,
        ) = await self.get_latest_episode_metadata(url)

        print(f"Audio URL: {audio_url}")

        audio_buffer, size_mb = await self.download_audio(audio_url)

        print(f"Downloaded original audio, size: {size_mb:.2f} MB")

        return audio_buffer, feed_metadata, episode_metadata

    def _generate_guid_from_url(self, url: str) -> str:
        """Generate deterministic GUID from URL using SHA256 hash."""
        return hashlib.sha256(url.encode()).hexdigest()[:16]

    def _safe_get_str(self, obj, key: str, default: str = "") -> str:
        """Safely extract string value from feedparser object."""
        if not hasattr(obj, key):
            return default

        value = getattr(obj, key, default)

        if isinstance(value, list):
            return value[0] if value else default
        elif isinstance(value, str):
            return value
        else:
            return str(value) if value else default

    def _extract_image_url(self, obj) -> str:
        """Extract image URL from feed or episode object."""
        if hasattr(obj, "image"):
            image = obj.image
            if isinstance(image, dict):
                return image.get("href", "")
            elif hasattr(image, "href"):
                return image.href
        return ""

    def _extract_itunes_category(self, feed_dict) -> str:
        """Extract iTunes category from feed, defaulting to Technology."""
        if hasattr(feed_dict, "itunes_category"):
            category = feed_dict.itunes_category
            if isinstance(category, str):
                return category
            elif isinstance(category, dict):
                return category.get("text", "Technology")
        return "Technology"
