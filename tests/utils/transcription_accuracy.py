import re
from typing import List, Tuple
import jiwer
from source.models import WordTimestamp


def normalize_text(text: str) -> str:
    return re.sub(r"[^\w\s]", "", text).lower().strip()


def calculate_word_accuracy(
    actual: List[WordTimestamp], expected: List[dict]
) -> Tuple[float, int, int, int, int]:
    # Normalize both word lists
    reference = " ".join([normalize_text(w["word"]) for w in expected])
    hypothesis = " ".join([normalize_text(w.word) for w in actual])

    # Calculate WER and get detailed metrics using jiwer
    output = jiwer.process_words(reference, hypothesis)

    # Extract metrics
    wer = output.wer
    substitutions = output.substitutions
    deletions = output.deletions
    insertions = output.insertions
    total_words = output.substitutions + output.deletions + output.hits

    accuracy = (1 - wer) * 100
    return accuracy, substitutions, deletions, insertions, total_words


def calculate_timing_accuracy(
    actual: List[WordTimestamp],
    expected: List[dict],
    tolerance_seconds: float = 0.5,
) -> Tuple[float, int, int]:
    """
    Uses jiwer's alignment to match words, then checks timing
    accuracy for aligned word pairs.
    """
    # Normalize words and build strings
    reference = " ".join([normalize_text(w["word"]) for w in expected])
    hypothesis = " ".join([normalize_text(w.word) for w in actual])

    # Get alignment from jiwer
    output = jiwer.process_words(reference, hypothesis)

    if len(output.alignments) == 0:
        return 0.0, 0, 0

    # Process alignments - jiwer gives us aligned chunks with word index ranges
    timing_matches = 0
    total_aligned = 0

    # Get the alignment chunks
    alignment = output.alignments[0]  # We have single sentence

    for chunk in alignment:
        if chunk.type == "equal":
            # Chunk represents a range of matching words
            # ref_start_idx to ref_end_idx are matching words
            num_words = chunk.ref_end_idx - chunk.ref_start_idx

            for i in range(num_words):
                ref_idx = chunk.ref_start_idx + i
                hyp_idx = chunk.hyp_start_idx + i

                total_aligned += 1

                ref_start = expected[ref_idx]["start"]
                ref_end = expected[ref_idx]["end"]
                hyp_start = actual[hyp_idx].start
                hyp_end = actual[hyp_idx].end

                start_diff = abs(ref_start - hyp_start)
                end_diff = abs(ref_end - hyp_end)

                if start_diff <= tolerance_seconds and end_diff <= tolerance_seconds:
                    timing_matches += 1

    accuracy = (timing_matches / total_aligned * 100) if total_aligned > 0 else 0.0
    return accuracy, timing_matches, total_aligned


def format_accuracy_report(
    word_accuracy: float,
    substitutions: int,
    deletions: int,
    insertions: int,
    total_words: int,
    timing_accuracy: float,
    timing_correct: int,
    timing_total: int,
    tolerance: float = 0.5,
) -> str:
    """
    Format a human-readable accuracy report using WER metrics.
    """
    wer = 100 - word_accuracy
    return f"""
Transcription Accuracy Report (Word Error Rate)
================================================
Word Accuracy:    {word_accuracy:.2f}% (WER: {wer:.2f}%)
  Total words:    {total_words}
  Substitutions:  {substitutions}
  Deletions:      {deletions}
  Insertions:     {insertions}

Timing Accuracy:  {timing_accuracy:.2f}% ({timing_correct}/{timing_total} aligned words within ±{tolerance}s)
    """.strip()
