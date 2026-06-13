"""E2E transcription test — hits real Cloudflare Whisper API.

Requires CF_ACCOUNT_ID and CF_API_TOKEN in .env.
Run with:  mise run e2e
Skip with: mise run test  (unit tests only)
"""

import json
import os
from pathlib import Path

import pytest

from src.transcriber import Transcriber
from tests.utils.transcription_accuracy import (
    calculate_timing_accuracy,
    calculate_word_accuracy,
    format_accuracy_report,
)

FIXTURES = Path(__file__).parent / "fixtures"
AUDIO_FILE = FIXTURES / "ft-news-briefing.mp3"
EXPECTED_FILE = FIXTURES / "ft-news-briefing-expected.json"

WORD_ACCURACY_THRESHOLD = 90.0
TIMING_ACCURACY_THRESHOLD = 80.0
TIMING_TOLERANCE_S = 0.5


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_transcribe_ft_news_briefing():
    account_id = os.environ.get("CF_ACCOUNT_ID")
    api_token = os.environ.get("CF_API_TOKEN")
    if not account_id or not api_token:
        pytest.skip("CF_ACCOUNT_ID and CF_API_TOKEN required")

    expected = json.loads(EXPECTED_FILE.read_text())
    audio = AUDIO_FILE.read_bytes()

    transcriber = Transcriber(account_id=account_id, api_token=api_token)
    result = await transcriber.transcribe(audio)

    assert len(result) > 0, "Transcription should not be empty"

    word_accuracy, subs, dels, ins, total = calculate_word_accuracy(result, expected)
    timing_accuracy, timing_correct, timing_total = calculate_timing_accuracy(
        result, expected, tolerance_seconds=TIMING_TOLERANCE_S
    )

    report = format_accuracy_report(
        word_accuracy,
        subs,
        dels,
        ins,
        total,
        timing_accuracy,
        timing_correct,
        timing_total,
        tolerance=TIMING_TOLERANCE_S,
    )
    print(f"\n{report}")

    assert word_accuracy >= WORD_ACCURACY_THRESHOLD, (
        f"Word accuracy {word_accuracy:.2f}% below {WORD_ACCURACY_THRESHOLD}% threshold"
    )
    assert timing_accuracy >= TIMING_ACCURACY_THRESHOLD, (
        f"Timing accuracy {timing_accuracy:.2f}% below {TIMING_ACCURACY_THRESHOLD}% threshold"
    )
