import pytest
from src.advert_detector import OpenAIGPTAdvertDetector
from src.models import WordTimestamp, AdvertSegment


class TestOpenAIGPTAdvertDetector:
    """Unit tests for OpenAIGPTAdvertDetector."""

    def test_init(self):
        """Test initialization of OpenAIGPTAdvertDetector."""
        detector = OpenAIGPTAdvertDetector(
            api_key="test-key",
            model_name="gpt-4o-mini",
            base_url="https://api.openai.com/v1",
        )

        assert detector.api_key == "test-key"
        assert detector.base_url == "https://api.openai.com/v1"
        assert detector.agent is not None

    def test_init_defaults(self):
        """Test initialization with default values."""
        detector = OpenAIGPTAdvertDetector(api_key="test-key", model_name="gpt-4o-mini")

        assert detector.api_key == "test-key"
        assert detector.base_url is None

    def test_serialize_word_timestamps(self):
        """Test serialization of word timestamps."""
        detector = OpenAIGPTAdvertDetector(api_key="test-key", model_name="gpt-4o-mini")

        words = [
            WordTimestamp(word="Welcome", start=0.0, end=0.5),
            WordTimestamp(word="to", start=0.51, end=0.65),
            WordTimestamp(word="the", start=0.66, end=0.80),
            WordTimestamp(word="show", start=0.81, end=1.2),
        ]

        result = detector.serialize_word_timestamps(words)

        expected = (
            "<[s=0.00]Welcome[e=0.50]> "
            "<[s=0.51]to[e=0.65]> "
            "<[s=0.66]the[e=0.80]> "
            "<[s=0.81]show[e=1.20]>"
        )

        assert result == expected

    def test_serialize_empty_words(self):
        """Test serialization of empty list."""
        detector = OpenAIGPTAdvertDetector(api_key="test-key", model_name="gpt-4o-mini")

        result = detector.serialize_word_timestamps([])
        assert result == ""

    def test_serialize_word_timestamps_with_longer_text(self):
        """Test serialization with a more realistic example."""
        detector = OpenAIGPTAdvertDetector(api_key="test-key", model_name="gpt-4o-mini")

        words = [
            WordTimestamp(word="This", start=5.0, end=5.3),
            WordTimestamp(word="episode", start=5.31, end=5.8),
            WordTimestamp(word="is", start=5.81, end=5.9),
            WordTimestamp(word="sponsored", start=5.91, end=6.5),
            WordTimestamp(word="by", start=6.51, end=6.65),
            WordTimestamp(word="Acme", start=6.66, end=7.0),
            WordTimestamp(word="Corp", start=7.01, end=7.4),
        ]

        result = detector.serialize_word_timestamps(words)

        assert "<[s=5.00]This[e=5.30]>" in result
        assert "<[s=6.66]Acme[e=7.00]>" in result
        assert "<[s=7.01]Corp[e=7.40]>" in result

    @pytest.mark.asyncio
    @pytest.mark.e2e
    async def test_detect_advert_segments_e2e(self):
        """E2E test for detecting advert segments with real API."""
        import os

        api_key = os.environ.get("OPENAI_API_KEY")
        model_name = os.environ.get("LLM_MODEL")
        if not api_key or not model_name:
            pytest.skip("OPENAI_API_KEY and LLM_MODEL required")
        assert api_key and model_name  # narrow types

        detector = OpenAIGPTAdvertDetector(
            api_key=api_key,
            model_name=model_name,
            base_url=os.environ.get("OPENAI_BASE_URL") or None,
        )

        # Create word timestamps simulating a transcript with an ad
        words = []

        # "Welcome to the Tech Talk podcast"
        intro_words = [
            ("Welcome", 0.0, 0.5),
            ("to", 0.51, 0.65),
            ("the", 0.66, 0.80),
            ("Tech", 0.81, 1.1),
            ("Talk", 1.11, 1.5),
            ("podcast", 1.51, 2.2),
        ]

        # "This episode is brought to you by TechGear Pro" (ad segment)
        ad_words = [
            ("This", 3.0, 3.3),
            ("episode", 3.31, 3.8),
            ("is", 3.81, 3.95),
            ("brought", 3.96, 4.4),
            ("to", 4.41, 4.55),
            ("you", 4.56, 4.75),
            ("by", 4.76, 4.9),
            ("TechGear", 4.91, 5.5),
            ("Pro", 5.51, 5.9),
            ("makers", 5.91, 6.3),
            ("of", 6.31, 6.45),
            ("amazing", 6.46, 6.9),
            ("headphones", 6.91, 7.6),
        ]

        # "Today we're discussing AI with Dr. Jane Smith"
        content_words = [
            ("Today", 8.5, 8.9),
            ("we're", 8.91, 9.2),
            ("discussing", 9.21, 9.8),
            ("AI", 9.81, 10.2),
            ("with", 10.21, 10.45),
            ("Dr", 10.46, 10.7),
            ("Jane", 10.71, 11.0),
            ("Smith", 11.01, 11.4),
        ]

        # Combine all words
        for word, start, end in intro_words + ad_words + content_words:
            words.append(WordTimestamp(word=word, start=start, end=end))

        result = await detector.detect_advert_segments(words)

        # Should detect the TechGear Pro ad
        assert len(result) >= 1
        assert isinstance(result[0], AdvertSegment)
        # Ad should be somewhere between 3.0 and 7.6 seconds
        assert result[0].start_seconds >= 3.0
        assert result[0].end_seconds <= 7.6
        assert result[0].description
        assert len(result[0].description) > 0

    @pytest.mark.asyncio
    @pytest.mark.e2e
    async def test_detect_no_adverts_e2e(self):
        """E2E test when no adverts are present."""
        import os

        api_key = os.environ.get("OPENAI_API_KEY")
        model_name = os.environ.get("LLM_MODEL")
        if not api_key or not model_name:
            pytest.skip("OPENAI_API_KEY and LLM_MODEL required")
        assert api_key and model_name  # narrow types

        detector = OpenAIGPTAdvertDetector(
            api_key=api_key,
            model_name=model_name,
            base_url=os.environ.get("OPENAI_BASE_URL") or None,
        )

        # Create word timestamps with only content (no ads)
        words = [
            WordTimestamp(word="Welcome", start=0.0, end=0.5),
            WordTimestamp(word="to", start=0.51, end=0.65),
            WordTimestamp(word="the", start=0.66, end=0.80),
            WordTimestamp(word="show", start=0.81, end=1.2),
            WordTimestamp(word="Today", start=2.0, end=2.4),
            WordTimestamp(word="we're", start=2.41, end=2.7),
            WordTimestamp(word="discussing", start=2.71, end=3.3),
            WordTimestamp(word="climate", start=3.31, end=3.8),
            WordTimestamp(word="change", start=3.81, end=4.3),
        ]

        result = await detector.detect_advert_segments(words)
        assert result == []


# Commented out until GeminiAdvertDetector is implemented
# class TestGeminiAdvertDetector:
#     """Unit tests for GeminiAdvertDetector."""
#
#     def test_init(self):
#         """Test initialization of GeminiAdvertDetector."""
#         detector = GeminiAdvertDetector(
#             api_key="test-key", model="gemini-2.0-flash-exp"
#         )
#
#         assert detector.api_key == "test-key"
#         assert detector.model_name == "gemini-2.0-flash-exp"
#         assert detector.agent is not None
#
#     def test_init_defaults(self):
#         """Test initialization with default values."""
#         detector = GeminiAdvertDetector(api_key="test-key")
#
#         assert detector.api_key == "test-key"
#         assert detector.model_name == "gemini-2.0-flash-exp"
#
#     def test_serialize_word_timestamps(self):
#         """Test serialization of word timestamps."""
#         detector = GeminiAdvertDetector(api_key="test-key")
#
#         words = [
#             WordTimestamp(word="Welcome", start=0.0, end=0.5),
#             WordTimestamp(word="to", start=0.51, end=0.65),
#             WordTimestamp(word="the", start=0.66, end=0.80),
#             WordTimestamp(word="show", start=0.81, end=1.2),
#         ]
#
#         result = detector.serialize_word_timestamps(words)
#
#         expected = (
#             "<[s=0.00]Welcome[e=0.50]> "
#             "<[s=0.51]to[e=0.65]> "
#             "<[s=0.66]the[e=0.80]> "
#             "<[s=0.81]show[e=1.20]>"
#         )
#
#         assert result == expected
#
#     def test_serialize_empty_words(self):
#         """Test serialization of empty list."""
#         detector = GeminiAdvertDetector(api_key="test-key")
#
#         result = detector.serialize_word_timestamps([])
#         assert result == ""
#
#     @pytest.mark.asyncio
#     @pytest.mark.e2e
#     async def test_detect_advert_segments_e2e(self):
#         """E2E test for detecting advert segments with real API."""
#         import os
#
#         api_key = os.environ.get("GEMINI_API_KEY")
#         if not api_key:
#             pytest.skip("GEMINI_API_KEY not set")
#
#         detector = GeminiAdvertDetector(api_key=api_key)
#
#         # Create word timestamps simulating a transcript with an ad
#         words = []
#
#         # "Welcome to the Tech Talk podcast"
#         intro_words = [
#             ("Welcome", 0.0, 0.5),
#             ("to", 0.51, 0.65),
#             ("the", 0.66, 0.80),
#             ("Tech", 0.81, 1.1),
#             ("Talk", 1.11, 1.5),
#             ("podcast", 1.51, 2.2),
#         ]
#
#         # "This episode is brought to you by TechGear Pro" (ad segment)
#         ad_words = [
#             ("This", 3.0, 3.3),
#             ("episode", 3.31, 3.8),
#             ("is", 3.81, 3.95),
#             ("brought", 3.96, 4.4),
#             ("to", 4.41, 4.55),
#             ("you", 4.56, 4.75),
#             ("by", 4.76, 4.9),
#             ("TechGear", 4.91, 5.5),
#             ("Pro", 5.51, 5.9),
#             ("makers", 5.91, 6.3),
#             ("of", 6.31, 6.45),
#             ("amazing", 6.46, 6.9),
#             ("headphones", 6.91, 7.6),
#         ]
#
#         # "Today we're discussing AI with Dr. Jane Smith"
#         content_words = [
#             ("Today", 8.5, 8.9),
#             ("we're", 8.91, 9.2),
#             ("discussing", 9.21, 9.8),
#             ("AI", 9.81, 10.2),
#             ("with", 10.21, 10.45),
#             ("Dr", 10.46, 10.7),
#             ("Jane", 10.71, 11.0),
#             ("Smith", 11.01, 11.4),
#         ]
#
#         # Combine all words
#         for word, start, end in intro_words + ad_words + content_words:
#             words.append(WordTimestamp(word=word, start=start, end=end))
#
#         result = await detector.detect_advert_segments(words)
#
#         # Should detect the TechGear Pro ad
#         assert len(result) >= 1
#         assert isinstance(result[0], AdvertSegment)
#         # Ad should be somewhere between 3.0 and 7.6 seconds
#         assert result[0].start_seconds >= 3.0
#         assert result[0].end_seconds <= 7.6
#         assert result[0].description
#         assert len(result[0].description) > 0
#
#     @pytest.mark.asyncio
#     @pytest.mark.e2e
#     async def test_detect_no_adverts_e2e(self):
#         """E2E test when no adverts are present."""
#         import os
#
#         api_key = os.environ.get("GEMINI_API_KEY")
#         if not api_key:
#             pytest.skip("GEMINI_API_KEY not set")
#
#         detector = GeminiAdvertDetector(api_key=api_key)
#
#         # Create word timestamps with only content (no ads)
#         words = [
#             WordTimestamp(word="Welcome", start=0.0, end=0.5),
#             WordTimestamp(word="to", start=0.51, end=0.65),
#             WordTimestamp(word="the", start=0.66, end=0.80),
#             WordTimestamp(word="show", start=0.81, end=1.2),
#             WordTimestamp(word="Today", start=2.0, end=2.4),
#             WordTimestamp(word="we're", start=2.41, end=2.7),
#             WordTimestamp(word="discussing", start=2.71, end=3.3),
#             WordTimestamp(word="climate", start=3.31, end=3.8),
#             WordTimestamp(word="change", start=3.81, end=4.3),
#         ]
#
#         # Should raise ValueError when no adverts detected
#         with pytest.raises(ValueError, match="No advert segments detected"):
#             await detector.detect_advert_segments(words)
