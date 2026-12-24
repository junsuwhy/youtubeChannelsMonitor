from datetime import datetime, timezone
from typing import Annotated, Optional, Any, List

from pydantic import AfterValidator, BaseModel, field_validator


def _normalize_tags(tags: List[str]) -> List[str]:
    """Store hashtags without '#', split on commas, drop blanks and duplicates.

    Commas cannot be part of a tag: GET /channels?tags= uses them as separator.
    """
    result: dict[str, str] = {}
    for raw in tags:
        for part in raw.replace("，", ",").split(","):
            tag = part.strip().lstrip("#＃").strip()
            if tag:
                result.setdefault(tag.lower(), tag)
    return list(result.values())


Tags = Annotated[List[str], AfterValidator(_normalize_tags)]


class ChannelCreate(BaseModel):
    youtube_channel_id: str
    channel_name: Optional[str] = None
    tags: Optional[Tags] = None
    source: str = "manual"


class ChannelUpdate(BaseModel):
    channel_name: Optional[str] = None
    tags: Optional[Tags] = None
    status: Optional[str] = None
    description: Optional[str] = None


class ChannelResponse(BaseModel):
    id: int
    youtube_channel_id: str
    channel_name: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[Any] = None
    topic_categories: Optional[Any] = None
    country: Optional[str] = None
    custom_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    status: str
    source: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    subscriber_count: Optional[int] = None
    video_count: Optional[int] = None
    total_view_count: Optional[int] = None

    model_config = {"from_attributes": True}

    @field_validator("created_at", "updated_at", mode="after")
    @classmethod
    def ensure_utc(cls, v: Optional[datetime]) -> Optional[datetime]:
        if v is not None and v.tzinfo is None:
            return v.replace(tzinfo=timezone.utc)
        return v


class ChannelListResponse(BaseModel):
    items: List[ChannelResponse]
    total: int
    page: int
    limit: int
