import pytest
from io import BytesIO
from pydub import AudioSegment
from source.audio_editor import PydubAudioEditor
from source.models import AdvertSegment


@pytest.fixture
def sample_audio_bytes() -> bytes:
    """Generate 10 seconds of silent audio as MP3."""
    audio = AudioSegment.silent(duration=10000)  # 10 seconds in ms
    buffer = BytesIO()
    audio.export(buffer, format="mp3")
    return buffer.getvalue()


@pytest.fixture
def editor() -> PydubAudioEditor:
    """Create an AudioEditor instance."""
    return PydubAudioEditor()


class TestPydubAudioEditor:
    def test_remove_no_segments_returns_original(
        self, editor: PydubAudioEditor, sample_audio_bytes: bytes
    ):
        """Test that passing empty segments list returns original audio."""
        result = editor.remove_segments(sample_audio_bytes, [])

        # Load both to compare durations
        original = AudioSegment.from_file(BytesIO(sample_audio_bytes))
        cleaned = AudioSegment.from_file(BytesIO(result))

        assert len(original) == len(cleaned)

    def test_remove_single_segment_middle(
        self, editor: PydubAudioEditor, sample_audio_bytes: bytes
    ):
        """Test removing a single segment from the middle of audio."""
        # Remove 2 seconds from middle (3.0s - 5.0s)
        segments = [AdvertSegment(start_seconds=3.0, end_seconds=5.0, description="Ad")]

        result = editor.remove_segments(sample_audio_bytes, segments)

        # Should be 8 seconds (10 - 2)
        cleaned = AudioSegment.from_file(BytesIO(result))
        assert abs(len(cleaned) - 8000) < 100  # Allow 100ms tolerance

    def test_remove_multiple_segments(
        self, editor: PydubAudioEditor, sample_audio_bytes: bytes
    ):
        """Test removing multiple non-overlapping segments."""
        # Remove 1s from 1.0-2.0 and 2s from 5.0-7.0 (total 3s removed)
        segments = [
            AdvertSegment(start_seconds=1.0, end_seconds=2.0, description="Ad 1"),
            AdvertSegment(start_seconds=5.0, end_seconds=7.0, description="Ad 2"),
        ]

        result = editor.remove_segments(sample_audio_bytes, segments)

        # Should be 7 seconds (10 - 3)
        cleaned = AudioSegment.from_file(BytesIO(result))
        assert abs(len(cleaned) - 7000) < 100  # Allow 100ms tolerance

    def test_remove_segment_at_start(
        self, editor: PydubAudioEditor, sample_audio_bytes: bytes
    ):
        """Test removing segment at the very beginning."""
        segments = [AdvertSegment(start_seconds=0.0, end_seconds=2.0, description="Ad")]

        result = editor.remove_segments(sample_audio_bytes, segments)

        cleaned = AudioSegment.from_file(BytesIO(result))
        assert abs(len(cleaned) - 8000) < 100  # 10 - 2 = 8 seconds

    def test_remove_segment_at_end(
        self, editor: PydubAudioEditor, sample_audio_bytes: bytes
    ):
        """Test removing segment at the very end."""
        segments = [
            AdvertSegment(start_seconds=8.0, end_seconds=10.0, description="Ad")
        ]

        result = editor.remove_segments(sample_audio_bytes, segments)

        cleaned = AudioSegment.from_file(BytesIO(result))
        assert abs(len(cleaned) - 8000) < 100  # 10 - 2 = 8 seconds

    def test_overlapping_segments_raises_error(
        self, editor: PydubAudioEditor, sample_audio_bytes: bytes
    ):
        """Test that overlapping segments raise ValueError."""
        segments = [
            AdvertSegment(start_seconds=2.0, end_seconds=5.0, description="Ad 1"),
            AdvertSegment(
                start_seconds=4.0, end_seconds=7.0, description="Ad 2"
            ),  # Overlaps!
        ]

        with pytest.raises(ValueError, match="overlaps"):
            editor.remove_segments(sample_audio_bytes, segments)

    def test_segment_exceeds_duration_raises_error(
        self, editor: PydubAudioEditor, sample_audio_bytes: bytes
    ):
        """Test that segment beyond audio duration raises ValueError."""
        segments = [
            AdvertSegment(
                start_seconds=8.0, end_seconds=15.0, description="Ad"
            )  # Beyond 10s!
        ]

        with pytest.raises(ValueError, match="audio duration is only"):
            editor.remove_segments(sample_audio_bytes, segments)

    def test_negative_start_time_raises_error(
        self, editor: PydubAudioEditor, sample_audio_bytes: bytes
    ):
        """Test that negative start time raises ValueError."""
        segments = [
            AdvertSegment(start_seconds=-1.0, end_seconds=2.0, description="Ad")
        ]

        with pytest.raises(ValueError, match="negative start time"):
            editor.remove_segments(sample_audio_bytes, segments)

    def test_negative_end_time_raises_error(
        self, editor: PydubAudioEditor, sample_audio_bytes: bytes
    ):
        """Test that negative end time raises ValueError."""
        segments = [
            AdvertSegment(start_seconds=1.0, end_seconds=-2.0, description="Ad")
        ]

        with pytest.raises(ValueError, match="negative end time"):
            editor.remove_segments(sample_audio_bytes, segments)

    def test_start_equals_end_raises_error(
        self, editor: PydubAudioEditor, sample_audio_bytes: bytes
    ):
        """Test that start >= end raises ValueError."""
        segments = [AdvertSegment(start_seconds=5.0, end_seconds=5.0, description="Ad")]

        with pytest.raises(ValueError, match="start .* >= end"):
            editor.remove_segments(sample_audio_bytes, segments)

    def test_start_greater_than_end_raises_error(
        self, editor: PydubAudioEditor, sample_audio_bytes: bytes
    ):
        """Test that start > end raises ValueError."""
        segments = [AdvertSegment(start_seconds=7.0, end_seconds=5.0, description="Ad")]

        with pytest.raises(ValueError, match="start .* >= end"):
            editor.remove_segments(sample_audio_bytes, segments)

    def test_entire_audio_covered_raises_error(
        self, editor: PydubAudioEditor, sample_audio_bytes: bytes
    ):
        """Test that covering entire audio with ads raises ValueError."""
        segments = [
            AdvertSegment(start_seconds=0.0, end_seconds=10.0, description="Ad")
        ]

        with pytest.raises(ValueError, match="cover the entire audio duration"):
            editor.remove_segments(sample_audio_bytes, segments)

    def test_multiple_segments_covering_entire_audio_raises_error(
        self, editor: PydubAudioEditor, sample_audio_bytes: bytes
    ):
        """Test that multiple consecutive segments covering entire audio raises error."""
        segments = [
            AdvertSegment(start_seconds=0.0, end_seconds=5.0, description="Ad 1"),
            AdvertSegment(start_seconds=5.0, end_seconds=10.0, description="Ad 2"),
        ]

        with pytest.raises(ValueError, match="cover the entire audio duration"):
            editor.remove_segments(sample_audio_bytes, segments)

    def test_segments_sorted_automatically(
        self, editor: PydubAudioEditor, sample_audio_bytes: bytes
    ):
        """Test that segments are processed correctly even if not sorted."""
        # Provide segments in reverse order
        segments = [
            AdvertSegment(start_seconds=7.0, end_seconds=8.0, description="Ad 2"),
            AdvertSegment(start_seconds=2.0, end_seconds=3.0, description="Ad 1"),
        ]

        result = editor.remove_segments(sample_audio_bytes, segments)

        # Should successfully remove both (2s total)
        cleaned = AudioSegment.from_file(BytesIO(result))
        assert abs(len(cleaned) - 8000) < 100  # 10 - 2 = 8 seconds

    def test_consecutive_segments_no_gap(
        self, editor: PydubAudioEditor, sample_audio_bytes: bytes
    ):
        """Test consecutive segments with no gap between them."""
        # Two segments back-to-back
        segments = [
            AdvertSegment(start_seconds=3.0, end_seconds=5.0, description="Ad 1"),
            AdvertSegment(start_seconds=5.0, end_seconds=7.0, description="Ad 2"),
        ]

        result = editor.remove_segments(sample_audio_bytes, segments)

        # Should remove 4 seconds total (3-7)
        cleaned = AudioSegment.from_file(BytesIO(result))
        assert abs(len(cleaned) - 6000) < 100  # 10 - 4 = 6 seconds

    def test_very_short_segment(
        self, editor: PydubAudioEditor, sample_audio_bytes: bytes
    ):
        """Test removing a very short segment (< 1 second)."""
        segments = [AdvertSegment(start_seconds=5.0, end_seconds=5.5, description="Ad")]

        result = editor.remove_segments(sample_audio_bytes, segments)

        # Should remove 0.5 seconds
        cleaned = AudioSegment.from_file(BytesIO(result))
        assert abs(len(cleaned) - 9500) < 100  # 10 - 0.5 = 9.5 seconds

    def test_precise_timestamp_handling(
        self, editor: PydubAudioEditor, sample_audio_bytes: bytes
    ):
        """Test that precise timestamps (with decimals) are handled correctly."""
        segments = [
            AdvertSegment(start_seconds=1.234, end_seconds=2.567, description="Ad")
        ]

        result = editor.remove_segments(sample_audio_bytes, segments)

        # Should remove 1.333 seconds (2.567 - 1.234)
        cleaned = AudioSegment.from_file(BytesIO(result))
        expected_duration = 10000 - (2567 - 1234)  # in ms
        assert abs(len(cleaned) - expected_duration) < 100


@pytest.mark.e2e
class TestPydubAudioEditorE2E:
    def test_remove_segment_from_real_audio(self, editor: PydubAudioEditor):
        """E2E test with real audio file (if available)."""
        # Create a simple audio file with a tone for testing
        # Generate 5 seconds of audio with a 1000 Hz tone
        from pydub.generators import Sine

        tone = Sine(1000).to_audio_segment(duration=5000)
        buffer = BytesIO()
        tone.export(buffer, format="mp3")
        audio_bytes = buffer.getvalue()

        # Remove middle second (2.0-3.0)
        segments = [AdvertSegment(start_seconds=2.0, end_seconds=3.0, description="Ad")]

        result = editor.remove_segments(audio_bytes, segments)

        # Verify result is valid audio
        cleaned = AudioSegment.from_file(BytesIO(result))
        assert abs(len(cleaned) - 4000) < 100  # 5 - 1 = 4 seconds

        # Verify it's actually audio data (not corrupted)
        assert len(result) > 0
        assert cleaned.frame_rate > 0
