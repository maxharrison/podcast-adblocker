"""Test configuration and fixtures."""
import pytest
from unittest.mock import Mock, MagicMock
from io import BytesIO


@pytest.fixture(autouse=True)
def mock_pydub(monkeypatch):
    """Mock pydub AudioSegment to avoid requiring ffmpeg in tests."""

    class MockAudioSegment:
        def __init__(self, data=b"", duration_ms=0):
            self._data = data
            self._duration_ms = duration_ms

        def __len__(self):
            """Return duration in milliseconds."""
            return self._duration_ms

        def __getitem__(self, key):
            """Support slicing operations."""
            if isinstance(key, slice):
                start = key.start or 0
                stop = key.stop or self._duration_ms
                new_duration = stop - start
                return MockAudioSegment(self._data, new_duration)
            raise TypeError("AudioSegment indices must be slices")

        def __add__(self, other):
            """Support concatenation."""
            if isinstance(other, MockAudioSegment):
                new_duration = self._duration_ms + other._duration_ms
                return MockAudioSegment(self._data + other._data, new_duration)
            raise TypeError("Can only concatenate AudioSegment objects")

        def export(self, out_f, format=None):
            """Mock export - just write some fake data."""
            # Write duration as 4 bytes + some padding
            duration_bytes = self._duration_ms.to_bytes(4, 'little')
            fake_audio = duration_bytes + b'\x00' * 100
            out_f.write(fake_audio)
            return out_f

        @staticmethod
        def silent(duration=0):
            """Create silent audio of specified duration in ms."""
            return MockAudioSegment(b"", duration)

        @staticmethod
        def from_file(file, format=None):
            """Mock loading audio from file."""
            if isinstance(file, BytesIO):
                data = file.read()
                # Extract duration from first 4 bytes
                if len(data) >= 4:
                    duration_ms = int.from_bytes(data[:4], 'little')
                    return MockAudioSegment(data, duration_ms)
            return MockAudioSegment(b"", 1000)

    # Patch pydub.AudioSegment
    import sys
    from unittest.mock import MagicMock

    # Create mock pydub module
    mock_pydub_module = MagicMock()
    mock_pydub_module.AudioSegment = MockAudioSegment

    # Patch it in sys.modules
    sys.modules['pydub'] = mock_pydub_module
    sys.modules['pydub.generators'] = MagicMock()

    yield

    # Cleanup
    if 'pydub' in sys.modules:
        del sys.modules['pydub']
    if 'pydub.generators' in sys.modules:
        del sys.modules['pydub.generators']
