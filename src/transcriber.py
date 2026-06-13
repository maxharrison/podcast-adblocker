from typing import List
import httpx
import base64
import asyncio
from pydub import AudioSegment
import io
import ssl
from .models import WordTimestamp


TIMEOUT = 240
CONNECT_TIMEOUT = 10
SEGMENT_LENGTH = 60
MAX_RETRIES = 5
RETRY_DELAY = 5
MAX_CONCURRENT_REQUESTS = (
    3  # Limit concurrent API requests to avoid overwhelming the API
)


class Transcriber:
    def __init__(self, account_id: str, api_token: str) -> None:
        self.account_id = account_id
        self.api_token = api_token

    async def _retry_request(
        self, api_url: str, headers: dict, payload: dict, retries: int = MAX_RETRIES
    ) -> dict:
        try:
            print(f"Making API request (retries left: {retries})")
            httpx_timeout = httpx.Timeout(TIMEOUT, connect=CONNECT_TIMEOUT)
            async with httpx.AsyncClient(timeout=httpx_timeout) as client:
                response = await client.post(api_url, headers=headers, json=payload)
                response.raise_for_status()
                print("API request successful")
                return response.json()
        except (
            httpx.HTTPStatusError,
            httpx.TimeoutException,
            httpx.RequestError,
            ssl.SSLError,
        ) as e:
            print(f"API request failed: {type(e).__name__}: {e}")
            should_retry = retries > 0 and (
                isinstance(
                    e, (httpx.TimeoutException, httpx.RequestError, ssl.SSLError)
                )
                or (
                    isinstance(e, httpx.HTTPStatusError)
                    and e.response.status_code in (429, *range(500, 600))
                )
            )
            if should_retry:
                print(f"Retrying in {RETRY_DELAY} seconds...")
                await asyncio.sleep(RETRY_DELAY)
                return await self._retry_request(api_url, headers, payload, retries - 1)
            print("Max retries exceeded, raising exception")
            raise

    async def transcribe_cloudflare_whisper_large_v3_turbo(self, audio: bytes) -> dict:
        api_url = f"https://api.cloudflare.com/client/v4/accounts/{self.account_id}/ai/run/@cf/openai/whisper-large-v3-turbo"
        headers = {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": "application/json",
        }

        audio_base64 = base64.b64encode(audio).decode("utf-8")
        payload = {"audio": audio_base64}

        return await self._retry_request(api_url, headers, payload)

    def parse_transcription(self, data: dict) -> List[WordTimestamp]:
        """Parse transcription dict to list of WordTimestamps"""
        word_timestamps = []

        for segment in data["result"]["segments"]:
            for word in segment["words"] or []:
                word_timestamps.append(
                    WordTimestamp(
                        word=word["word"].strip(), start=word["start"], end=word["end"]
                    )
                )

        return word_timestamps

    async def split_audio(self, audio: bytes) -> List[bytes]:
        """Split audio into segments of specified length in seconds"""
        print(f"Splitting audio into {SEGMENT_LENGTH}s segments...")
        # Load audio from bytes
        audio_segment = AudioSegment.from_file(io.BytesIO(audio))
        print(f"Audio duration: {len(audio_segment) / 1000:.1f}s")

        # Convert segment_length to milliseconds
        segment_length_ms = SEGMENT_LENGTH * 1000

        segments = []
        for i in range(0, len(audio_segment), segment_length_ms):
            chunk = audio_segment[i : i + segment_length_ms]

            # Export chunk back to bytes
            buffer = io.BytesIO()
            chunk.export(buffer, format="mp3")
            segments.append(buffer.getvalue())

        print(f"Created {len(segments)} audio segments")
        return segments

    async def combine_transcriptions(
        self, transcriptions_segments: List[List[WordTimestamp]]
    ) -> List[WordTimestamp]:
        """Combine transcription segments with adjusted timestamps"""
        combined = []

        for segment_index, segment in enumerate(transcriptions_segments):
            # Calculate time offset for this segment
            time_offset = segment_index * SEGMENT_LENGTH

            # Adjust timestamps for each word in the segment
            for word in segment:
                adjusted_word = WordTimestamp(
                    word=word.word,
                    start=word.start + time_offset,
                    end=word.end + time_offset,
                )
                combined.append(adjusted_word)

        return combined

    async def _transcribe_with_semaphore(
        self, semaphore: asyncio.Semaphore, segment: bytes, index: int
    ) -> dict:
        """Transcribe a segment with semaphore-controlled concurrency"""
        async with semaphore:
            print(f"Transcribing segment {index + 1}...")
            return await self.transcribe_cloudflare_whisper_large_v3_turbo(segment)

    async def transcribe(self, audio: bytes) -> List[WordTimestamp]:
        print("Starting transcription process...")
        audios = await self.split_audio(audio)

        # Create semaphore to limit concurrent requests
        semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)

        print(
            f"Transcribing {len(audios)} segments (max {MAX_CONCURRENT_REQUESTS} concurrent)..."
        )
        transcriptions = await asyncio.gather(
            *(
                self._transcribe_with_semaphore(semaphore, segment, i)
                for i, segment in enumerate(audios)
            )
        )

        print("Parsing transcription results...")
        transcriptions_segments = [
            self.parse_transcription(transcription) for transcription in transcriptions
        ]

        print("Combining transcription segments...")
        transcription_segments = await self.combine_transcriptions(
            transcriptions_segments
        )

        print("Transcription complete")
        return transcription_segments
