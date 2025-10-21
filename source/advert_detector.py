from typing import Protocol
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.models.google import GoogleModel
from pydantic_ai.providers.google import GoogleProvider
from .models import WordTimestamp, AdvertSegment


class AdvertDetector(Protocol):
    """Protocol for detecting advertisement segments in podcast transcripts."""

    def serialize_word_timestamps(self, words: list[WordTimestamp]) -> str:
        """Serialize word timestamps into a format suitable for LLM input."""
        ...

    async def detect_advert_segments(
        self, words: list[WordTimestamp]
    ) -> list[AdvertSegment]:
        """Detect advertisement segments from word timestamps."""
        ...


class PydanticAIAdvertDetector(AdvertDetector):
    SYSTEM_PROMPT = """
You are an expert podcast advert segment detector.

Your task is to identify segments in the podcast transcript that are advertisements or promotional content. These are sections of audio that:
- Promote sponsors, products, services, or the podcast itself.
- Are **not integral to the main content** or discussion.
- Could be removed without harming the listener's understanding of the core episode.

Return a list of start and end times (in seconds) for each advert segment, along with a short plain-text description (1 short sentence) of what the advert is promoting.

Do **not** include content-related discussions or native ads that are tightly integrated into the episode's subject matter.

### Input Format:
You will receive a transcript where each word is individually timestamped in the format:
<[s=12.00]word[e=12.50]> <[s=12.51]next[e=12.89]> ...

Each word has its own precise start and end time in seconds.

### Example Input Transcript:
<[s=0.00]Welcome[e=0.50]> <[s=0.51]to[e=0.70]> <[s=0.71]the[e=0.85]> <[s=0.86]show[e=1.20]> <[s=1.50]This[e=1.80]> <[s=1.81]episode[e=2.30]> <[s=2.31]is[e=2.45]> <[s=2.46]sponsored[e=3.00]> <[s=3.01]by[e=3.15]> <[s=3.16]Acme[e=3.50]> <[s=3.51]Corp[e=4.00]> <[s=5.00]Now[e=5.30]> <[s=5.31]let's[e=5.60]> <[s=5.61]discuss[e=6.00]> <[s=6.01]AI[e=6.30]>

### Expected Output:
{
  "advert_segments": [
    {
      "start_seconds": 1.50,
      "end_seconds": 4.00,
      "description": "Promotional message for Acme Corp."
    }
  ]
}

Make sure the resulting podcast audio **still makes logical sense and flows naturally** after removing these segments.
""".strip()

    def __init__(
        self, model
    ):
        self.agent: Agent[None, list[AdvertSegment]] = Agent(
            model,
            output_type=list[AdvertSegment],
            system_prompt=self.SYSTEM_PROMPT,
        )

    def serialize_word_timestamps(self, words: list[WordTimestamp]) -> str:
        return " ".join(
            f"<[s={word.start:.2f}]{word.word}[e={word.end:.2f}]>" for word in words
        )

    async def detect_advert_segments(
        self, words: list[WordTimestamp]
    ) -> list[AdvertSegment]:
        serialized = self.serialize_word_timestamps(words)

        # Run the agent
        result = await self.agent.run(serialized)

        # Get the parsed data
        advert_segments = result.output

        if not advert_segments or len(advert_segments) == 0:
            raise ValueError("No advert segments detected")

        return advert_segments


class OpenAIGPTAdvertDetector(PydanticAIAdvertDetector):
    def __init__(
        self,
        api_key: str,
        base_url: str | None = None,
    ):
        self.api_key = api_key
        self.base_url = base_url

        provider = OpenAIProvider(api_key=api_key, base_url=base_url)
        model = OpenAIChatModel('gpt-5-mini', provider=provider)

        super().__init__(model)


# class GeminiAdvertDetector(PydanticAIAdvertDetector):
#     def __init__(
#         self,
#         api_key: str,
#         model: str = "gemini-2.0-flash-exp",
#     ):
#         self.api_key = api_key
#         self.model_name = model

#         provider = GoogleProvider(api_key=api_key)
#         gemini_model = GoogleModel(model, provider=provider)

#         super().__init__(gemini_model)
