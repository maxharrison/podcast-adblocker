from pydantic import BaseModel
# from typing import Optional


# class TimeRange(BaseModel):
#     start_seconds: float
#     end_seconds: float


# class TextSegment(TimeRange):
#     text: str


class FeedMetadata(BaseModel):
    title: str
    description: str
    language: str
    image_url: str
    author: str


class EpisodeMetadata(BaseModel):
    title: str
    guid: str
    publish_date: str
    description: str
