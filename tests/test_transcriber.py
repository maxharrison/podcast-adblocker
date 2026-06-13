import io
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from pydub.generators import Sine

from src.models import WordTimestamp
from src.transcriber import SAMPLE_RATE, Transcriber


def make_audio(duration_seconds: float = 2.0) -> bytes:
    tone = Sine(440).to_audio_segment(duration=int(duration_seconds * 1000))
    buf = io.BytesIO()
    tone.export(buf, format="mp3")
    return buf.getvalue()


class TestTranscriberInit:
    def test_default_init(self):
        t = Transcriber()
        assert t._model_cache_dir is None
        assert t._asr_model is None
        assert t._vad is None
        assert t._align_model is None

    def test_init_with_cache_dir(self):
        t = Transcriber(model_cache_dir="/tmp/models")
        assert t._model_cache_dir == "/tmp/models"


class TestAudioToArray:
    def test_converts_to_float32_mono_16khz(self):
        t = Transcriber()
        audio = make_audio(1.0)
        arr = t._audio_to_array(audio)

        assert isinstance(arr, np.ndarray)
        assert arr.dtype == np.float32
        # Roughly 1 second of samples at 16kHz
        assert abs(len(arr) - SAMPLE_RATE) < SAMPLE_RATE * 0.1

    def test_normalised_range(self):
        t = Transcriber()
        arr = t._audio_to_array(make_audio(0.5))
        assert float(arr.max()) <= 1.0
        assert float(arr.min()) >= -1.0

    def test_stereo_collapsed_to_mono(self):
        t = Transcriber()
        stereo = Sine(440).to_audio_segment(duration=500).set_channels(2)
        buf = io.BytesIO()
        stereo.export(buf, format="mp3")
        arr = t._audio_to_array(buf.getvalue())
        assert arr.ndim == 1


@pytest.mark.asyncio
class TestTranscribeWithMocks:
    async def test_transcribe_returns_word_timestamps(self):
        t = Transcriber()
        seg = MagicMock()
        seg.text = "hello world"
        seg.start = 0.0
        seg.end = 1.0
        t._asr_model = MagicMock()
        t._asr_model.with_vad.return_value.recognize.return_value = [seg]
        t._vad = MagicMock()
        t._align_model = MagicMock()
        t._align_tokenizer = MagicMock()

        mock_aligned = [
            {"text": "hello", "start": 0.0, "end": 0.4},
            {"text": "world", "start": 0.5, "end": 1.0},
        ]
        with (
            patch.object(t, "_load_models"),
            patch.object(t, "_align", return_value=mock_aligned),
        ):
            result = await t.transcribe(make_audio(1.0))

        assert len(result) == 2
        assert all(isinstance(w, WordTimestamp) for w in result)
        assert result[0].word == "hello"
        assert result[0].start == 0.0
        assert result[0].end == 0.4
        assert result[1].word == "world"

    async def test_transcribe_calls_load_models(self):
        t = Transcriber()
        seg = MagicMock()
        seg.text = "test"
        seg.start = 0.0
        seg.end = 0.5
        t._asr_model = MagicMock()
        t._asr_model.with_vad.return_value.recognize.return_value = [seg]
        t._vad = MagicMock()
        t._align_model = MagicMock()
        t._align_tokenizer = MagicMock()

        with (
            patch.object(t, "_load_models") as mock_load,
            patch.object(t, "_align", return_value=[]),
        ):
            await t.transcribe(make_audio(0.5))

        mock_load.assert_called_once()

    async def test_transcribe_passes_transcript_to_align(self):
        t = Transcriber()
        seg = MagicMock()
        seg.text = "one two three"
        seg.start = 0.0
        seg.end = 0.5
        t._asr_model = MagicMock()
        t._asr_model.with_vad.return_value.recognize.return_value = [seg]
        t._vad = MagicMock()
        t._align_model = MagicMock()
        t._align_tokenizer = MagicMock()

        with (
            patch.object(t, "_load_models"),
            patch.object(t, "_align", return_value=[]) as mock_align,
        ):
            await t.transcribe(make_audio(0.5))

        call_args = mock_align.call_args
        assert call_args[0][0] == "one two three"
        assert isinstance(call_args[0][1], np.ndarray)
