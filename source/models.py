from pydantic import BaseModel


class WordTimestamp(BaseModel):
    word: str
    start: float
    end: float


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
