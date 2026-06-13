import io
import os
from typing import Any

import numpy as np
from pydub import AudioSegment

from .models import WordTimestamp

SAMPLE_RATE = 16000


class Transcriber:
    def __init__(self, model_cache_dir: str | None = None) -> None:
        self._model_cache_dir = model_cache_dir
        self._asr_model: Any = None
        self._vad: Any = None
        self._align_model: Any = None  # onnxruntime InferenceSession
        self._align_tokenizer: Any = None

    def _load_models(self) -> None:
        import onnxruntime as rt  # type: ignore[import-untyped]
        import onnx_asr  # type: ignore[import-untyped]
        from ctc_forced_aligner import AlignmentSingleton  # type: ignore[import-untyped]

        if self._model_cache_dir:
            os.environ.setdefault("HF_HOME", self._model_cache_dir)

        if self._asr_model is None:
            print("Loading Parakeet TDT 0.6b v2...")
            # Disable onnxruntime's pre-allocated memory arena — without this the
            # encoder allocates buffers sized for its max context (~4009 frames)
            # regardless of actual input length, pushing peak RSS above 8 GB.
            sess_opts = rt.SessionOptions()
            sess_opts.enable_cpu_mem_arena = False
            self._asr_model = onnx_asr.load_model(
                "nemo-parakeet-tdt-0.6b-v2", asr_config={"sess_options": sess_opts}
            )

        if self._vad is None:
            print("Loading Silero VAD...")
            self._vad = onnx_asr.load_vad("silero")

        if self._align_model is None:
            print("Loading MMS forced alignment model...")
            # ctc_forced_aligner loads its InferenceSession without options, so we
            # temporarily patch the constructor to inject arena=False before it runs.
            _orig_init = rt.InferenceSession.__init__

            def _no_arena_init(self_sess: Any, path: Any, *args: Any, sess_options: Any = None, **kw: Any) -> None:
                if sess_options is None:
                    sess_options = rt.SessionOptions()
                sess_options.enable_cpu_mem_arena = False
                _orig_init(self_sess, path, *args, sess_options=sess_options, **kw)

            rt.InferenceSession.__init__ = _no_arena_init  # type: ignore[method-assign]
            try:
                singleton = AlignmentSingleton()
            finally:
                rt.InferenceSession.__init__ = _orig_init  # type: ignore[method-assign]
            self._align_model = singleton.alignment_model
            self._align_tokenizer = singleton.alignment_tokenizer

    def _audio_to_array(self, audio: bytes) -> np.ndarray:  # type: ignore[type-arg]
        segment = AudioSegment.from_file(io.BytesIO(audio))
        segment = segment.set_channels(1).set_frame_rate(SAMPLE_RATE)
        samples = np.array(segment.get_array_of_samples(), dtype=np.float32) / 32768.0
        return samples

    @staticmethod
    def _clean_for_alignment(text: str) -> str:
        """Strip characters MMS can't emit: digits, hyphens, percent signs, etc.
        Hyphens become spaces so compound words stay as separate tokens."""
        import re
        text = text.replace("-", " ")
        text = re.sub(r"[^a-zA-Z\s']", " ", text)
        return re.sub(r"\s+", " ", text).strip()

    def _align(self, transcript_text: str, audio_array: "np.ndarray") -> list[dict]:  # type: ignore[type-arg]
        """Run MMS forced alignment. Returns list of {text, start, end, score} dicts."""
        from ctc_forced_aligner import (  # type: ignore[import-untyped]
            generate_emissions,
            get_alignments,
            get_spans,
            postprocess_results,
            preprocess_text,
        )

        emissions, stride = generate_emissions(
            self._align_model, audio_array, batch_size=8
        )
        # romanize=False is correct for English
        tokens_starred, text_starred = preprocess_text(
            transcript_text, romanize=False, language="eng"
        )
        segments, scores, blank_token = get_alignments(
            emissions, tokens_starred, self._align_tokenizer
        )
        spans = get_spans(tokens_starred, segments, blank_token)
        return postprocess_results(text_starred, spans, stride, scores)  # type: ignore[no-any-return]

    async def transcribe(self, audio: bytes) -> list[WordTimestamp]:
        self._load_models()
        assert self._asr_model is not None
        assert self._vad is not None
        assert self._align_model is not None
        assert self._align_tokenizer is not None

        print("Converting audio...")
        audio_array = self._audio_to_array(audio)

        print("Transcribing with Parakeet TDT + Silero VAD...")
        segments = list(self._asr_model.with_vad(self._vad).recognize(
            audio_array, sample_rate=SAMPLE_RATE
        ))
        total_words = sum(len(s.text.split()) for s in segments)
        print(f"Got {total_words} words across {len(segments)} VAD segments")

        # Align each VAD segment independently — aligning the full audio in one
        # pass causes CTC drift on long recordings (>5 min).
        print("Running MMS forced alignment per segment...")
        result: list[WordTimestamp] = []
        for i, seg in enumerate(segments):
            if not seg.text.strip():
                continue
            start_sample = int(seg.start * SAMPLE_RATE)
            end_sample = int(seg.end * SAMPLE_RATE)
            chunk = audio_array[start_sample:end_sample]
            try:
                aligned = self._align(self._clean_for_alignment(seg.text), chunk)
            except Exception as e:
                print(f"  Segment {i} alignment failed ({e}), skipping")
                continue
            for w in aligned:
                result.append(WordTimestamp(
                    word=w["text"],
                    start=round(seg.start + w["start"], 3),
                    end=round(seg.start + w["end"], 3),
                ))

        print(f"Alignment complete: {len(result)} words")
        return result
