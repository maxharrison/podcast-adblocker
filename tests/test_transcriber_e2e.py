# import pytest
# import os
# import sys
# import json

# sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# from source.transcriber import Transcriber
# from source.models import WordTimestamp
# from tests.utils.transcription_accuracy import (
#     calculate_word_accuracy,
#     calculate_timing_accuracy,
#     format_accuracy_report,
# )


# @pytest.mark.asyncio
# @pytest.mark.e2e
# class TestTranscriberE2E:
#     def setup_method(self):
#         self.account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID")
#         self.api_token = os.getenv("CLOUDFLARE_API_TOKEN")

#         if not self.account_id or not self.api_token:
#             pytest.skip(
#                 "CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN required for this E2E test"
#             )

#         self.transcriber = Transcriber(self.account_id, self.api_token)

#     def load_test_audio(self, filename):
#         fixture_path = os.path.join(os.path.dirname(__file__), "fixtures", filename)
#         with open(fixture_path, "rb") as f:
#             return f.read()

#     async def test_transcribe(
#         self, word_accuracy_threshold=95.0, timing_accuracy_threshold=95.0
#     ):
#         fixture_path = os.path.join(
#             os.path.dirname(__file__), "fixtures", "ft-news-briefing-expected.json"
#         )
#         with open(fixture_path, "r") as f:
#             expected = json.load(f)

#         audio_data = self.load_test_audio("ft-news-briefing.mp3")
#         actual = await self.transcriber.transcribe(audio_data)

#         assert isinstance(actual, list)
#         assert len(actual) > 0, "Transcription should not be empty"
#         for segment in actual:
#             assert isinstance(segment, WordTimestamp)

#         # Calculate accuracy metrics using Word Error Rate (WER)
#         word_accuracy, subs, dels, ins, total_words = calculate_word_accuracy(
#             actual, expected
#         )
#         timing_accuracy, timing_correct, timing_total = calculate_timing_accuracy(
#             actual, expected, tolerance_seconds=0.5
#         )

#         # Assert accuracy thresholds
#         word_pass = word_accuracy >= word_accuracy_threshold
#         timing_pass = timing_accuracy >= timing_accuracy_threshold
#         overall_pass = word_pass and timing_pass

#         # Generate and print report
#         report = format_accuracy_report(
#             word_accuracy,
#             subs,
#             dels,
#             ins,
#             total_words,
#             timing_accuracy,
#             timing_correct,
#             timing_total,
#         )

#         status = "✓ PASS" if overall_pass else "✗ FAIL"
#         print(f"\n{report}")
#         print(f"\nTest Result: {status}")

#         if not word_pass:
#             print(f"  - Word accuracy {word_accuracy:.2f}% is below 90% threshold")
#         if not timing_pass:
#             print(f"  - Timing accuracy {timing_accuracy:.2f}% is below 80% threshold")

#         assert word_pass, f"Word accuracy {word_accuracy:.2f}% is below 90% threshold"
#         assert timing_pass, (
#             f"Timing accuracy {timing_accuracy:.2f}% is below 80% threshold"
#         )
