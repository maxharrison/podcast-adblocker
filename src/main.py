import os
import asyncio
from .config import get_secrets
from .podcast_downloader import PodcastDownloader
from .transcriber import Transcriber
from .advert_detector import OpenAIGPTAdvertDetector
from .audio_editor import PydubAudioEditor
from .feed_exporter import S3FeedExporter


class PodcastProcessor:
    def __init__(
        self,
        podcast_downloader,
        transcriber,
        advert_detector,
        audio_editor,
        feed_exporter,
    ):
        self.podcast_downloader = podcast_downloader
        self.transcriber = transcriber
        self.advert_detector = advert_detector
        self.audio_editor = audio_editor
        self.feed_exporter = feed_exporter

    async def process_podcast(self, podcast_url: str) -> str:
        """Process a single podcast: download, transcribe, detect ads, remove ads, export."""
        print(f"\n{'=' * 60}")
        print(f"Processing podcast from URL: {podcast_url}")
        print(f"{'=' * 60}")

        print("\nFetching latest episode metadata...")
        (
            feed_metadata,
            episode_metadata,
            audio_url,
        ) = await self.podcast_downloader.get_latest_episode_metadata(podcast_url)

        # Auto-detect podcast name from feed metadata
        podcast_name = feed_metadata.title
        print(f"Podcast: {podcast_name}")
        print(f"Latest episode: {episode_metadata.title}")

        print("\nChecking if episode already processed...")
        exists = await self.feed_exporter.check_episode_exists(
            feed_metadata, episode_metadata
        )

        if exists:
            print("✓ Episode already processed, skipping")
            episode_key = f"{feed_metadata.guid}/{episode_metadata.guid}.ogg"
            return f"{self.feed_exporter.public_url}/{episode_key}"

        print("Episode not found in S3, proceeding with processing...")

        print("\nDownloading audio file...")
        audio_buffer, size_mb = await self.podcast_downloader.download_audio(audio_url)
        print(f"Downloaded original audio, size: {size_mb:.2f} MB")

        print("\nTranscribing podcast...")
        transcription = await self.transcriber.transcribe(audio_buffer)
        print(f"Podcast transcribed: {len(transcription)} words")

        print("\nDetecting advertisement segments...")
        advert_segments = await self.advert_detector.detect_advert_segments(
            transcription
        )
        print(f"Found {len(advert_segments)} advertisement segment(s):")
        for i, ad in enumerate(advert_segments, 1):
            print(
                f"  Ad {i}: {ad.start_seconds:.2f}s - {ad.end_seconds:.2f}s ({ad.description})"
            )

        print("\nRemoving advertisement segments from audio...")
        advertisement_free_audio = self.audio_editor.remove_segments(
            audio_buffer, advert_segments
        )
        print("Advertisements removed successfully")

        print("\nExporting cleaned episode to S3 and updating RSS feed...")
        episode_url = await self.feed_exporter.export(
            advertisement_free_audio,
            feed_metadata,
            episode_metadata,
        )

        print(f"\n✓ Completed: {podcast_name}")
        return episode_url


async def main(podcast_url: str) -> str:
    """
    Process a single podcast from the given URL.

    Args:
        podcast_url: RSS feed URL of the podcast to process

    Returns:
        Public URL of the uploaded episode
    """
    secrets = get_secrets()

    processor = PodcastProcessor(
        PodcastDownloader(),
        Transcriber(
            secrets["CLOUDFLARE_ACCOUNT_ID"],
            secrets["CLOUDFLARE_API_TOKEN"],
        ),
        OpenAIGPTAdvertDetector(
            api_key=secrets["OPENAI_API_KEY"],
        ),
        PydubAudioEditor(),
        S3FeedExporter(
            endpoint_url=secrets["S3_ENDPOINT"],
            access_key_id=secrets["S3_ACCESS_KEY_ID"],
            secret_access_key=secrets["S3_SECRET_ACCESS_KEY"],
            bucket_name=secrets["S3_BUCKET_NAME"],
            public_url=secrets["S3_PUBLIC_URL"],
        ),
    )

    episode_url = await processor.process_podcast(podcast_url)
    return episode_url


if __name__ == "__main__":
    # Get podcast URL from environment variable
    url = os.environ.get("PODCAST_URL")
    if not url:
        raise ValueError(
            "PODCAST_URL environment variable is required. "
            "Usage: PODCAST_URL=https://... python -m src.main"
        )

    asyncio.run(main(url))
