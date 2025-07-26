import os
import asyncio
from .podcast_downloader import PodcastDownloader
from .transcriber import Transcriber
# from .models import TextSegment


class PodcastProcessor:
    def __init__(
        self,
        podcast_downloader,
        transcriber,
        podcast_feed_url: str,
    ):
        self.podcast_downloader = podcast_downloader
        self.transcriber = transcriber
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
        print(f"Podcast transcribed: {len(transcription)} segments")

        print("\nSaving transcription to file...")
        transcription_text = "\n".join(
            [
                f"[{segment.start_seconds:.2f}s - {segment.end_seconds:.2f}s] {segment.text}"
                for segment in transcription
            ]
        )

        with open("transcription.txt", "w") as f:
            f.write(transcription_text)
        print("Transcription saved to transcription.txt")


async def main() -> str:
    processor = PodcastProcessor(
        PodcastDownloader(),
        Transcriber(
            os.environ["CLOUDFLARE_ACCOUNT_ID"],
            os.environ["CLOUDFLARE_API_TOKEN"],
        ),
        os.environ["PODCAST_URL"],
    )

    await processor.run()
    return "Success"


if __name__ == "__main__":
    asyncio.run(main())
