from typing import Protocol
from io import BytesIO
from pydub import AudioSegment
from .models import AdvertSegment


class AudioEditor(Protocol):
    """Protocol for removing advertisement segments from audio."""

    def load_audio(self, audio_bytes: bytes) -> AudioSegment:
        """Load audio bytes and return AudioSegment."""
        ...

    def remove_segments(
        self, audio_bytes: bytes, segments_to_remove: list[AdvertSegment]
    ) -> bytes:
        """Remove specified segments from audio and return cleaned audio as Opus."""
        ...

    def extract_segments(
        self, audio_bytes: bytes, segments: list[AdvertSegment]
    ) -> list[bytes]:
        """Extract specified segments from audio as individual clips."""
        ...


class PydubAudioEditor(AudioEditor):
    def load_audio(self, audio_bytes: bytes) -> AudioSegment:
        """Load audio bytes and return AudioSegment."""
        return AudioSegment.from_file(BytesIO(audio_bytes))

    def remove_segments(
        self, audio_bytes: bytes, segments_to_remove: list[AdvertSegment]
    ) -> bytes:
        """
        Remove advertisement segments from audio.

        Args:
            audio_bytes: Original audio as bytes
            segments_to_remove: List of AdvertSegment objects to remove

        Returns:
            Cleaned audio as bytes in Opus format (OGG container)

        Raises:
            ValueError: If segments are invalid (overlapping, out of bounds, etc.)
        """
        if not segments_to_remove:
            return audio_bytes

        audio = AudioSegment.from_file(BytesIO(audio_bytes))
        audio_duration = len(audio) / 1000.0  # Convert ms to seconds

        sorted_segments = self._sort_segments(segments_to_remove)

        self._validate_segments(sorted_segments, audio_duration)

        keep_segments = self._calculate_keep_segments(sorted_segments, audio_duration)

        if not keep_segments:
            raise ValueError("Advertisement segments cover the entire audio duration")

        # Slice and concatenate keep segments
        cleaned_audio = AudioSegment.empty()
        for start_sec, end_sec in keep_segments:
            start_ms = int(start_sec * 1000)
            end_ms = int(end_sec * 1000)
            cleaned_audio += audio[start_ms:end_ms]

        # Export to Opus format (OGG container with libopus codec)
        output_buffer = BytesIO()
        try:
            cleaned_audio.export(output_buffer, format="ogg", codec="libopus")
        except Exception as e:
            raise ValueError(f"Failed to export cleaned audio as Opus: {e}")

        return output_buffer.getvalue()

    def _sort_segments(self, segments: list[AdvertSegment]) -> list[AdvertSegment]:
        return sorted(segments, key=lambda s: s.start_seconds)

    def _validate_segments(
        self, segments: list[AdvertSegment], audio_duration_seconds: float
    ) -> None:
        """
        Validate that segments are non-overlapping, within bounds, and properly ordered.

        Raises:
            ValueError: If any validation fails
        """
        for i, segment in enumerate(segments, 1):
            if segment.start_seconds < 0:
                raise ValueError(
                    f"Ad segment {i} has negative start time: {segment.start_seconds}s"
                )
            if segment.end_seconds < 0:
                raise ValueError(
                    f"Ad segment {i} has negative end time: {segment.end_seconds}s"
                )
            if segment.start_seconds >= segment.end_seconds:
                raise ValueError(
                    f"Ad segment {i} has invalid times: start ({segment.start_seconds}s) >= end ({segment.end_seconds}s)"
                )
            if segment.end_seconds > audio_duration_seconds:
                raise ValueError(
                    f"Ad segment {i} ends at {segment.end_seconds}s but audio duration is only {audio_duration_seconds:.2f}s"
                )
        for i in range(len(segments) - 1):
            current = segments[i]
            next_seg = segments[i + 1]
            if current.end_seconds > next_seg.start_seconds:
                raise ValueError(
                    f"Ad segment {i + 1} ({current.start_seconds:.1f}-{current.end_seconds:.1f}s) "
                    f"overlaps with segment {i + 2} ({next_seg.start_seconds:.1f}-{next_seg.end_seconds:.1f}s)"
                )

    def _calculate_keep_segments(
        self, segments_to_remove: list[AdvertSegment], total_duration: float
    ) -> list[tuple[float, float]]:
        """Calculate inverse segments (portions to keep)."""
        keep_segments = []
        current_time = 0.0

        for ad_segment in segments_to_remove:
            if current_time < ad_segment.start_seconds:
                keep_segments.append((current_time, ad_segment.start_seconds))
            current_time = ad_segment.end_seconds

        if current_time < total_duration:
            keep_segments.append((current_time, total_duration))

        return keep_segments

    def extract_segments(
        self, audio_bytes: bytes, segments: list[AdvertSegment]
    ) -> list[bytes]:
        """
        Extract advertisement segments as individual audio clips.

        Args:
            audio_bytes: Original audio as bytes
            segments: List of AdvertSegment objects to extract

        Returns:
            List of audio clips as bytes in Opus format (OGG container),
            one for each segment in the same order as the input
        """
        if not segments:
            return []

        audio = AudioSegment.from_file(BytesIO(audio_bytes))

        clips = []
        for segment in segments:
            start_ms = int(segment.start_seconds * 1000)
            end_ms = int(segment.end_seconds * 1000)
            clip = audio[start_ms:end_ms]

            output_buffer = BytesIO()
            clip.export(output_buffer, format="ogg", codec="libopus")
            clips.append(output_buffer.getvalue())

        return clips
