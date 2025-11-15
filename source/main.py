import os
import asyncio
from .podcast_downloader import PodcastDownloader
from .transcriber import Transcriber
from .advert_detector import OpenAIGPTAdvertDetector
from .audio_editor import PydubAudioEditor


class PodcastProcessor:
    def __init__(
        self,
        podcast_downloader,
        transcriber,
        advert_detector,
        audio_editor,
        podcast_feed_url: str,
    ):
        self.podcast_downloader = podcast_downloader
        self.transcriber = transcriber
        self.advert_detector = advert_detector
        self.audio_editor = audio_editor
        self.podcast_feed_url = podcast_feed_url

    async def run(self) -> None:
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
        advert_segments = await self.advert_detector.detect_advert_segments(transcription)
        print(f"Found {len(advert_segments)} advertisement segment(s):")
        for i, ad in enumerate(advert_segments, 1):
            print(f"  Ad {i}: {ad.start_seconds:.2f}s - {ad.end_seconds:.2f}s ({ad.description})")

        print("\nRemoving advertisement segments from audio...")
        advertisement_free_audio = self.audio_editor.remove_segments(audio_buffer, advert_segments)
        print(f"Advertisements removed successfully")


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
        os.environ["PODCAST_URL"],
    )

    await processor.run()
    return "Success"


if __name__ == "__main__":
    asyncio.run(main())
