"""E2E transcription test — runs real Parakeet TDT + MMS against the FT News Briefing fixture.

Requires models to be downloaded (~600MB ASR + ~300MB MMS). On first run, models
are fetched and cached in ./models/. Subsequent runs use the cache.

Run with:  mise run e2e
Skip with: mise run test  (unit tests only)
"""

import json
from pathlib import Path

import pytest

from src.transcriber import Transcriber

FIXTURES = Path(__file__).parent / "fixtures"
AUDIO_FILE = FIXTURES / "ft-news-briefing.mp3"
EXPECTED_FILE = FIXTURES / "ft-news-briefing-expected.json"

# Allow up to 10% word count difference — cleaning strips numbers/hyphens which
# the reference file includes, so counts won't match exactly.
WORD_COUNT_TOLERANCE = 0.10
# Last word should end within 10s of the reference (generous — segment boundaries
# shift slightly depending on VAD).
LAST_WORD_TOLERANCE_S = 10.0


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_transcribe_ft_news_briefing():
    audio = AUDIO_FILE.read_bytes()
    expected = json.loads(EXPECTED_FILE.read_text())

    t = Transcriber(model_cache_dir="./models")
    result = await t.transcribe(audio)

    # Basic sanity: got a meaningful number of words
    expected_count = len(expected)
    actual_count = len(result)
    assert abs(actual_count - expected_count) <= expected_count * WORD_COUNT_TOLERANCE, (
        f"Word count mismatch: got {actual_count}, expected ~{expected_count}"
    )

    # Timestamps are monotonically non-decreasing
    for i in range(1, len(result)):
        assert result[i].start >= result[i - 1].start, (
            f"Timestamps not monotonic at word {i}: "
            f"{result[i-1].word!r}@{result[i-1].start} then {result[i].word!r}@{result[i].start}"
        )

    # Each word's end >= start
    for w in result:
        assert w.end >= w.start, f"Word {w.word!r} has end < start: {w.start} > {w.end}"

    # First word starts near the beginning of the audio
    assert result[0].start < 2.0, f"First word starts too late: {result[0].start:.2f}s"

    # Last word ends near the end of the audio (reference last word ends at ~720s)
    last_exp_end = expected[-1]["end"]
    assert abs(result[-1].end - last_exp_end) <= LAST_WORD_TOLERANCE_S, (
        f"Last word end far off: got {result[-1].end:.1f}s, expected ~{last_exp_end:.1f}s"
    )
