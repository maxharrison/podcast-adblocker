import hashlib
import aiohttp
import feedparser
from abc import ABC, abstractmethod
from typing import Protocol, Tuple
from .models import FeedMetadata, EpisodeMetadata


class PodcastDownloaderInterface(Protocol):
    async def download_latest_episode(self, url: str) -> Tuple[bytes, FeedMetadata, EpisodeMetadata]:
        """Download the latest episode and return audio buffer with metadata."""
        ...


class PodcastDownloader:
    async def download_latest_episode(self, url: str) -> Tuple[bytes, FeedMetadata, EpisodeMetadata]:

        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                xml_content = await response.text()
        
        feed = feedparser.parse(xml_content)
        
        if not feed.entries:
            raise ValueError("No episodes found in the feed")
        
        latest_episode = feed.entries[0]
        audio_url = latest_episode.enclosures[0].url if latest_episode.enclosures else None
        
        if not audio_url:
            raise ValueError("No audio URL found in the latest episode")

        async with aiohttp.ClientSession() as session:
            async with session.get(audio_url) as response:
                audio_buffer = await response.read()
        
        print(f"Downloaded original audio, size: {len(audio_buffer) / (1024 * 1024):.2f} MB")

        feed_metadata = FeedMetadata(
            title=feed.feed.title,
            description=feed.feed.description,
            language=feed.feed.language,
            image_url=feed.feed.image.href,
            author=feed.feed.author
        )

        episode_metadata = EpisodeMetadata(
            title=latest_episode.title,
            guid=latest_episode.guid,
            publish_date=latest_episode.published,
            description=latest_episode.description,
            # image_url=latest_episode.image.href,
        )
        
        return audio_buffer, feed_metadata, episode_metadata