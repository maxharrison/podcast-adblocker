from pydantic import BaseModel


class WordTimestamp(BaseModel):
    word: str
    start: float
    end: float


class AdvertSegment(BaseModel):
    start_seconds: float
    end_seconds: float
    description: str


class FeedMetadata(BaseModel):
    title: str
    description: str
    language: str
    image_url: str
    author: str
    guid: str
    link: str
    category: str = "Technology"
    explicit: str = "no"


class EpisodeMetadata(BaseModel):
    title: str
    guid: str
    publish_date: str
    description: str
    link: str | None = None
    image_url: str | None = None
    explicit: str | None = None
