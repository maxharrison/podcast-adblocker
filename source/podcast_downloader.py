import httpx
import feedparser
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

    async def download_latest_episode(
        self, url: str
    ) -> Tuple[bytes, FeedMetadata, EpisodeMetadata]:
        feed = await self.download_feed(url)

        if not feed.entries:
            raise ValueError("No episodes found in the feed")

        latest_episode = feed.entries[0]
        audio_url = (
            latest_episode.enclosures[0].url if latest_episode.enclosures else None
        )

        if not audio_url:
            raise ValueError("No audio URL found in the latest episode")

        print(f"Audio URL: {audio_url}")

        audio_buffer, size_mb = await self.download_audio(audio_url)

        print(f"Downloaded original audio, size: {size_mb:.2f} MB")

        feed_metadata = FeedMetadata(
            title=feed.feed.title,
            description=feed.feed.description,
            language=feed.feed.language,
            image_url=feed.feed.image.href,
            author=feed.feed.author,
        )

        episode_metadata = EpisodeMetadata(
            title=latest_episode.title,
            guid=latest_episode.guid,
            publish_date=latest_episode.published,
            description=latest_episode.description,
        )

        return audio_buffer, feed_metadata, episode_metadata
