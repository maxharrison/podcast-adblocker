import pytest
import sys
import os
import respx
import httpx
import ssl
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from source.transcriber import Transcriber
from source.models import WordTimestamp


class TestTranscriber:
    def setup_method(self):
        self.transcriber = Transcriber("test_account_id", "test_api_token")

    def test_init(self):
        """Test transcriber initialization."""
        assert self.transcriber.account_id == "test_account_id"
        assert self.transcriber.api_token == "test_api_token"

    def test_parse_transcription(self):
        """Test parsing transcription response."""
        mock_response = {
            "result": {
                "segments": [
                    {
                        "words": [
                            {"word": "Hello", "start": 0.0, "end": 0.5},
                            {"word": " world", "start": 0.5, "end": 1.0},
                        ]
                    },
                    {
                        "words": [
                            {"word": "How", "start": 1.0, "end": 1.3},
                            {"word": " are", "start": 1.3, "end": 1.6},
                            {"word": " you", "start": 1.6, "end": 2.0},
                        ]
                    },
                ]
            }
        }

        result = self.transcriber.parse_transcription(mock_response)

        assert len(result) == 5
        assert all(isinstance(word, WordTimestamp) for word in result)

        assert result[0].word == "Hello"
        assert result[0].start == 0.0
        assert result[0].end == 0.5

        assert result[1].word == "world"
        assert result[1].start == 0.5
        assert result[1].end == 1.0

    @pytest.mark.asyncio
    async def test_combine_transcriptions(self):
        """Test combining transcription segments with time offsets."""
        segments = [
            [
                WordTimestamp(word="Hello", start=0.0, end=0.5),
                WordTimestamp(word="world", start=0.5, end=1.0),
            ],
            [
                WordTimestamp(word="How", start=0.0, end=0.3),
                WordTimestamp(word="are", start=0.3, end=0.6),
                WordTimestamp(word="you", start=0.6, end=1.0),
            ],
        ]

        result = await self.transcriber.combine_transcriptions(segments)

        assert len(result) == 5

        # First segment should have no offset
        assert result[0].word == "Hello"
        assert result[0].start == 0.0
        assert result[0].end == 0.5

        # Second segment should have 60s offset
        assert result[2].word == "How"
        assert result[2].start == 60.0
        assert result[2].end == 60.3

    @pytest.mark.asyncio
    @respx.mock
    async def test_transcribe_cloudflare_whisper_success(self):
        """Test successful API call to Cloudflare Whisper."""
        mock_response = {
            "result": {
                "segments": [{"words": [{"word": "test", "start": 0.0, "end": 1.0}]}]
            }
        }

        respx.post(
            "https://api.cloudflare.com/client/v4/accounts/test_account_id/ai/run/@cf/openai/whisper-large-v3-turbo"
        ).mock(return_value=httpx.Response(200, json=mock_response))

        result = await self.transcriber.transcribe_cloudflare_whisper_large_v3_turbo(
            b"fake_audio_data"
        )

        assert result == mock_response

    @pytest.mark.asyncio
    @respx.mock
    @patch("asyncio.sleep", return_value=None)  # Mock sleep to avoid delays
    async def test_transcribe_cloudflare_whisper_retry_on_429(self, mock_sleep):
        """Test retry logic on rate limit."""
        mock_response = {
            "result": {
                "segments": [{"words": [{"word": "test", "start": 0.0, "end": 1.0}]}]
            }
        }

        # First call returns 429, second succeeds
        route = respx.post(
            "https://api.cloudflare.com/client/v4/accounts/test_account_id/ai/run/@cf/openai/whisper-large-v3-turbo"
        ).mock(
            side_effect=[
                httpx.Response(429),
                httpx.Response(200, json=mock_response),
            ]
        )

        result = await self.transcriber.transcribe_cloudflare_whisper_large_v3_turbo(
            b"fake_audio_data"
        )

        assert result == mock_response
        assert route.call_count == 2
        mock_sleep.assert_called_once_with(5)  # Verify it tried to sleep for 5 seconds

    @pytest.mark.asyncio
    @respx.mock
    @patch("asyncio.sleep", return_value=None)  # Mock sleep to avoid delays
    async def test_transcribe_cloudflare_whisper_max_retries_exceeded(self, mock_sleep):
        """Test that max retries are respected."""
        # All calls return 429
        respx.post(
            "https://api.cloudflare.com/client/v4/accounts/test_account_id/ai/run/@cf/openai/whisper-large-v3-turbo"
        ).mock(return_value=httpx.Response(429))

        with pytest.raises(httpx.HTTPStatusError):
            await self.transcriber.transcribe_cloudflare_whisper_large_v3_turbo(
                b"fake_audio_data"
            )

        # Should have slept 5 times (once per retry, MAX_RETRIES=5)
        assert mock_sleep.call_count == 5

    @pytest.mark.asyncio
    @respx.mock
    @patch("asyncio.sleep", return_value=None)  # Mock sleep to avoid delays
    async def test_transcribe_cloudflare_whisper_retry_on_ssl_error(self, mock_sleep):
        """Test retry logic on SSL errors."""
        mock_response = {
            "result": {
                "segments": [{"words": [{"word": "test", "start": 0.0, "end": 1.0}]}]
            }
        }

        # First call raises SSL error, second succeeds
        route = respx.post(
            "https://api.cloudflare.com/client/v4/accounts/test_account_id/ai/run/@cf/openai/whisper-large-v3-turbo"
        ).mock(
            side_effect=[
                ssl.SSLError("SSL: SSLV3_ALERT_BAD_RECORD_MAC"),
                httpx.Response(200, json=mock_response),
            ]
        )

        result = await self.transcriber.transcribe_cloudflare_whisper_large_v3_turbo(
            b"fake_audio_data"
        )

        assert result == mock_response
        assert route.call_count == 2
        mock_sleep.assert_called_once_with(5)  # Verify it tried to sleep for 5 seconds
