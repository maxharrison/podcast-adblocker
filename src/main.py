import os
import asyncio
from .config import get_secrets
from .podcast_downloader import PodcastDownloader
from .transcriber import Transcriber
from .advert_detector import OpenAIGPTAdvertDetector
from .audio_editor import PydubAudioEditor
from .feed_exporter import S3FeedExporter
from .db_tracker import EpisodeTracker


class PodcastProcessor:
    def __init__(
        self,
        podcast_downloader,
        transcriber,
        advert_detector,
        audio_editor,
        feed_exporter,
        episode_tracker: EpisodeTracker | None = None,
    ):
        self.podcast_downloader = podcast_downloader
        self.transcriber = transcriber
        self.advert_detector = advert_detector
        self.audio_editor = audio_editor
        self.feed_exporter = feed_exporter
        self.episode_tracker = episode_tracker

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

        # Register podcast in DynamoDB
        if self.episode_tracker:
            self.episode_tracker.register_podcast(feed_metadata, podcast_url)

        print("\nChecking if episode already processed...")
        exists = await self.feed_exporter.check_episode_exists(
            feed_metadata, episode_metadata
        )

        if exists:
            print("✓ Episode already processed, skipping")
            episode_key = f"{feed_metadata.guid}/{episode_metadata.guid}.ogg"
            return f"{self.feed_exporter.public_url}/{episode_key}"

        print("Episode not found in S3, proceeding with processing...")

        # Start tracking episode processing
        if self.episode_tracker:
            self.episode_tracker.start_episode_processing(
                feed_metadata, episode_metadata
            )

        try:
            print("\nDownloading audio file...")
            audio_buffer, size_mb = await self.podcast_downloader.download_audio(
                audio_url
            )
            print(f"Downloaded original audio, size: {size_mb:.2f} MB")

            # Get original duration for tracking
            original_duration_seconds = (
                len(self.audio_editor.load_audio(audio_buffer)) / 1000.0
            )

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

            print("\nExtracting advertisement clips...")
            ad_clips = self.audio_editor.extract_segments(audio_buffer, advert_segments)
            print(f"Extracted {len(ad_clips)} ad clip(s)")

            print("\nRemoving advertisement segments from audio...")
            advertisement_free_audio = self.audio_editor.remove_segments(
                audio_buffer, advert_segments
            )
            print("Advertisements removed successfully")

            # Get final duration for tracking
            final_duration_seconds = (
                len(self.audio_editor.load_audio(advertisement_free_audio)) / 1000.0
            )

            print("\nExporting cleaned episode to S3 and updating RSS feed...")
            episode_url = await self.feed_exporter.export(
                advertisement_free_audio,
                feed_metadata,
                episode_metadata,
            )

            print("\nUploading advertisement clips to S3...")
            ad_clip_urls = await self.feed_exporter.upload_ad_clips(
                ad_clips,
                feed_metadata.guid,
                episode_metadata.guid,
            )
            print(f"Uploaded {len(ad_clip_urls)} ad clip(s)")

            # Mark episode as completed
            if self.episode_tracker:
                self.episode_tracker.complete_episode_processing(
                    feed_metadata,
                    episode_metadata,
                    episode_url,
                    advert_segments,
                    original_duration_seconds,
                    final_duration_seconds,
                    ad_clip_urls,
                )

            print(f"\n✓ Completed: {podcast_name}")
            return episode_url

        except Exception as e:
            # Mark episode as failed
            if self.episode_tracker:
                self.episode_tracker.fail_episode_processing(
                    feed_metadata,
                    episode_metadata,
                    str(e),
                )
            raise


async def main(podcast_url: str) -> str:
    """
    Process a single podcast from the given URL.

    Args:
        podcast_url: RSS feed URL of the podcast to process

    Returns:
        Public URL of the uploaded episode
    """
    secrets = get_secrets()

    # Create episode tracker if DynamoDB table is configured
    episode_tracker: EpisodeTracker | None = None
    if os.environ.get("DYNAMODB_TABLE_NAME"):
        episode_tracker = EpisodeTracker()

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
        episode_tracker=episode_tracker,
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
