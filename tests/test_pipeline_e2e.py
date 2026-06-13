"""Full pipeline E2E test — transcribe, detect ads, remove them, write audio file.

Requires CF_ACCOUNT_ID, CF_API_TOKEN, OPENAI_API_KEY in .env.
Output written to tests/output/ft-news-briefing-clean.ogg — play it to verify.

Run with:  mise run e2e
"""

import os
from pathlib import Path

import pytest

from src.advert_detector import OpenAIGPTAdvertDetector
from src.audio_editor import PydubAudioEditor
from src.transcriber import Transcriber

FIXTURES = Path(__file__).parent / "fixtures"
OUTPUT_DIR = Path(__file__).parent / "output"
AUDIO_FILE = FIXTURES / "ft-news-briefing.mp3"


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_full_pipeline_outputs_clean_audio():
    account_id = os.environ.get("CF_ACCOUNT_ID")
    api_token = os.environ.get("CF_API_TOKEN")
    openai_key = os.environ.get("OPENAI_API_KEY")
    if not account_id or not api_token:
        pytest.skip("CF_ACCOUNT_ID and CF_API_TOKEN required")
    if not openai_key:
        pytest.skip("OPENAI_API_KEY required")
    assert account_id and api_token and openai_key  # narrow types

    audio = AUDIO_FILE.read_bytes()

    print("\nTranscribing...")
    transcriber = Transcriber(account_id=account_id, api_token=api_token)
    words = await transcriber.transcribe(audio)
    print(f"Got {len(words)} words")

    print("Detecting ads...")
    llm_model = os.environ.get("LLM_MODEL")
    if not llm_model:
        pytest.skip("LLM_MODEL required")
    detector = OpenAIGPTAdvertDetector(
        api_key=openai_key,
        model_name=llm_model,
        base_url=os.environ.get("OPENAI_BASE_URL") or None,
    )
    ad_segments = await detector.detect_advert_segments(words)
    if ad_segments:
        print(f"Found {len(ad_segments)} ad segment(s):")
        for i, ad in enumerate(ad_segments, 1):
            print(
                f"  Ad {i}: {ad.start_seconds:.1f}s – {ad.end_seconds:.1f}s  ({ad.description})"
            )
    else:
        print("No ads detected")

    print("Removing ads...")
    editor = PydubAudioEditor()
    clean_audio = editor.remove_segments(audio, ad_segments)

    OUTPUT_DIR.mkdir(exist_ok=True)
    output_path = OUTPUT_DIR / "ft-news-briefing-clean.ogg"
    output_path.write_bytes(clean_audio)
    print(f"Written to {output_path}")

    assert len(clean_audio) > 0
    assert output_path.exists()
