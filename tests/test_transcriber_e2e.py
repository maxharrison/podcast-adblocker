import pytest
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from source.transcriber import Transcriber
from source.models import WordTimestamp


@pytest.mark.asyncio
@pytest.mark.e2e
class TestTranscriberE2E:
    def setup_method(self):
        self.account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID")
        self.api_token = os.getenv("CLOUDFLARE_API_TOKEN")

        if not self.account_id or not self.api_token:
            pytest.skip(
                "CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN required for this E2E test"
            )

        self.transcriber = Transcriber(self.account_id, self.api_token)

    def load_test_audio(self, filename):
        fixture_path = os.path.join(os.path.dirname(__file__), "fixtures", filename)
        with open(fixture_path, "rb") as f:
            return f.read()

    async def test_transcribe(self):
        """Test the transcriber."""
        # TODO: Implement accuracy testing with 95% threshold
        # 
        # Plan:
        # 1. Generate Reference Fixture
        #    - Run transcriber on test audio to create baseline JSON fixture
        #    - Save expected WordTimestamp results in tests/fixtures/ft-news-briefing-expected.json
        #
        # 2. Create Accuracy Helper
        #    - Build tests/helpers/transcription_accuracy.py with:
        #      - Text normalization (lowercase, punctuation removal)
        #      - Word-level comparison functions  
        #      - Timing tolerance checking (±0.5s)
        #      - Accuracy percentage calculation
        #
        # 3. Update This Test
        #    - Load expected results from fixture
        #    - Calculate word accuracy (≥95% threshold)
        #    - Calculate timing accuracy (≥95% threshold)
        #    - Assert both metrics pass
        #
        # 4. Add Fixture Generation Script
        #    - Create utility to regenerate fixture when needed
        #    - Ensure reproducible baseline for regression testing
        
        audio_data = self.load_test_audio("ft-news-briefing.mp3")

        segments = await self.transcriber.transcribe(audio_data)

        assert isinstance(segments, list)
        for segment in segments:
            assert isinstance(segment, WordTimestamp)
