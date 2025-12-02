import os
import asyncio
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
        podcast_feed_url: str,
    ):
        self.podcast_downloader = podcast_downloader
        self.transcriber = transcriber
        self.advert_detector = advert_detector
        self.audio_editor = audio_editor
        self.feed_exporter = feed_exporter
        self.podcast_feed_url = podcast_feed_url

    async def run(self) -> str:
        print("Downloading latest episode...")
        (
            audio_buffer,
            feed_metadata,
            episode_metadata,
        ) = await self.podcast_downloader.download_latest_episode(self.podcast_feed_url)
        print("Podcast downloaded")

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

        # from .models import AdvertSegment
        # advert_segments = [
        #     AdvertSegment(start_seconds=5.0, end_seconds=10.0, description="Test Ad 1"),
        #     AdvertSegment(start_seconds=20.0, end_seconds=30.0, description="Test Ad 2"),
        # ]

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

        return episode_url


async def main() -> str:
    processor = PodcastProcessor(
        PodcastDownloader(),
        Transcriber(
            os.environ["CLOUDFLARE_ACCOUNT_ID"],
            os.environ["CLOUDFLARE_API_TOKEN"],
        ),
        OpenAIGPTAdvertDetector(
            api_key=os.environ["OPENAI_API_KEY"],
        ),
        PydubAudioEditor(),
        S3FeedExporter(
            endpoint_url=os.environ["S3_ENDPOINT"],
            access_key_id=os.environ["S3_ACCESS_KEY_ID"],
            secret_access_key=os.environ["S3_SECRET_ACCESS_KEY"],
            bucket_name=os.environ["S3_BUCKET_NAME"],
            public_url=os.environ["S3_PUBLIC_URL"],
        ),
        os.environ["PODCAST_URL"],
    )

    episode_url = await processor.run()
    return episode_url


if __name__ == "__main__":
    asyncio.run(main())
