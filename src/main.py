import asyncio
import os

from .config import get_config
from .db import EpisodeTracker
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
        episode_tracker: EpisodeTracker | None = None,
    ):
        self.podcast_downloader = podcast_downloader
        self.transcriber = transcriber
        self.advert_detector = advert_detector
        self.audio_editor = audio_editor
        self.feed_exporter = feed_exporter
        self.episode_tracker = episode_tracker

    async def process_podcast(self, podcast_url: str) -> str:
        print(f"\n{'=' * 60}")
        print(f"Processing: {podcast_url}")
        print(f"{'=' * 60}")

        print("\nFetching latest episode metadata...")
        (
            feed_metadata,
            episode_metadata,
            audio_url,
        ) = await self.podcast_downloader.get_latest_episode_metadata(podcast_url)
        print(f"Podcast: {feed_metadata.title}")
        print(f"Latest episode: {episode_metadata.title}")

        if self.episode_tracker:
            self.episode_tracker.register_podcast(feed_metadata, podcast_url)

        print("\nChecking if episode already processed...")
        exists = await self.feed_exporter.check_episode_exists(
            feed_metadata, episode_metadata
        )
        if exists:
            print("✓ Already processed, skipping")
            episode_key = f"{feed_metadata.guid}/{episode_metadata.guid}.ogg"
            return f"{self.feed_exporter.public_url}/{episode_key}"

        if self.episode_tracker:
            self.episode_tracker.start_episode_processing(
                feed_metadata, episode_metadata
            )

        try:
            print("\nDownloading audio...")
            audio_buffer, size_mb = await self.podcast_downloader.download_audio(
                audio_url
            )
            print(f"Downloaded {size_mb:.2f} MB")

            original_duration_seconds = (
                len(self.audio_editor.load_audio(audio_buffer)) / 1000.0
            )

            print("\nTranscribing...")
            transcription = await self.transcriber.transcribe(audio_buffer)
            print(f"Transcribed: {len(transcription)} words")

            print("\nDetecting ads...")
            advert_segments = await self.advert_detector.detect_advert_segments(
                transcription
            )
            print(f"Found {len(advert_segments)} ad segment(s):")
            for i, ad in enumerate(advert_segments, 1):
                print(
                    f"  Ad {i}: {ad.start_seconds:.2f}s - {ad.end_seconds:.2f}s ({ad.description})"
                )

            print("\nRemoving ads...")
            advertisement_free_audio = self.audio_editor.remove_segments(
                audio_buffer, advert_segments
            )

            final_duration_seconds = (
                len(self.audio_editor.load_audio(advertisement_free_audio)) / 1000.0
            )

            print("\nExporting to R2 and updating RSS...")
            episode_url = await self.feed_exporter.export(
                advertisement_free_audio, feed_metadata, episode_metadata
            )

            if self.episode_tracker:
                self.episode_tracker.complete_episode_processing(
                    feed_metadata,
                    episode_metadata,
                    episode_url,
                    advert_segments,
                    original_duration_seconds,
                    final_duration_seconds,
                )

            print(f"\n✓ Done: {feed_metadata.title}")
            return episode_url

        except Exception as e:
            if self.episode_tracker:
                self.episode_tracker.fail_episode_processing(
                    feed_metadata, episode_metadata, str(e)
                )
            raise


def _build_processor() -> PodcastProcessor:
    config = get_config()
    db_path = os.environ.get("DB_PATH", "podcast-adblocker.db")

    return PodcastProcessor(
        PodcastDownloader(),
        Transcriber(
            account_id=config["CF_ACCOUNT_ID"], api_token=config["CF_API_TOKEN"]
        ),
        OpenAIGPTAdvertDetector(
            api_key=config["OPENAI_API_KEY"],
            model_name=config["LLM_MODEL"],
            base_url=config.get("OPENAI_BASE_URL") or None,
        ),
        PydubAudioEditor(),
        S3FeedExporter(
            endpoint_url=config["S3_ENDPOINT"],
            access_key_id=config["S3_ACCESS_KEY_ID"],
            secret_access_key=config["S3_SECRET_ACCESS_KEY"],
            bucket_name=config["S3_BUCKET_NAME"],
            public_url=config["S3_PUBLIC_URL"],
        ),
        episode_tracker=EpisodeTracker(db_path),
    )


async def process_all() -> None:
    feed_urls_env = os.environ.get("PODCAST_FEED_URLS", "")
    feed_urls = [u.strip() for u in feed_urls_env.split(",") if u.strip()]

    if not feed_urls:
        print("No feed URLs configured. Set PODCAST_FEED_URLS env var.")
        return

    processor = _build_processor()
    succeeded, failed = 0, 0
    for url in feed_urls:
        try:
            await processor.process_podcast(url)
            succeeded += 1
        except Exception as e:
            print(f"Error processing {url}: {e}")
            failed += 1

    print(f"\nDone: {succeeded} succeeded, {failed} failed")


async def main(podcast_url: str) -> str:
    processor = _build_processor()
    return await processor.process_podcast(podcast_url)


async def process_audio_url(audio_url: str, output_path: str) -> None:
    """Download a direct audio URL, remove ads, write to a local file.

    Does not require S3 credentials or a database — only OPENAI_API_KEY + CF creds.
    """
    api_key = os.environ["OPENAI_API_KEY"]
    openai_base_url = os.environ.get("OPENAI_BASE_URL", "")

    downloader = PodcastDownloader()
    transcriber = Transcriber(
        account_id=os.environ["CF_ACCOUNT_ID"],
        api_token=os.environ["CF_API_TOKEN"],
    )
    detector = OpenAIGPTAdvertDetector(
        api_key=api_key,
        model_name=os.environ["LLM_MODEL"],
        base_url=openai_base_url or None,
    )
    editor = PydubAudioEditor()

    print(f"Downloading audio from {audio_url} ...")
    audio_bytes, size_mb = await downloader.download_audio(audio_url)
    print(f"Downloaded {size_mb:.2f} MB")

    print("Transcribing...")
    transcription = await transcriber.transcribe(audio_bytes)
    print(f"Transcribed {len(transcription)} words")

    print("Detecting ads...")
    ad_segments = await detector.detect_advert_segments(transcription)
    if ad_segments:
        print(f"Found {len(ad_segments)} ad segment(s):")
        for i, ad in enumerate(ad_segments, 1):
            print(
                f"  Ad {i}: {ad.start_seconds:.1f}s – {ad.end_seconds:.1f}s  ({ad.description})"
            )
    else:
        print("No ads detected")

    print("Removing ads...")
    clean_audio = editor.remove_segments(audio_bytes, ad_segments)

    with open(output_path, "wb") as f:
        f.write(clean_audio)
    print(f"Written to {output_path}")


if __name__ == "__main__":
    audio_url = os.environ.get("AUDIO_URL")
    single_url = os.environ.get("PODCAST_URL")
    if audio_url:
        output = os.environ.get("OUTPUT_PATH", "output.ogg")
        asyncio.run(process_audio_url(audio_url, output))
    elif single_url:
        asyncio.run(main(single_url))
    else:
        asyncio.run(process_all())
