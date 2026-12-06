from enum import StrEnum
from typing import Annotated, Any

from aiogram.utils.text_decorations import markdown_decoration
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


class MediaType(StrEnum):
    PHOTO = "photo"
    VIDEO = "video"
    GIF = "gif"


class MediaSize(BaseModel):
    height: int | None = None
    width: int | None = None


class MediaSchema(BaseModel):
    type: MediaType
    url: HttpUrl
    size: MediaSize | None = None
    duration_millis: float | None = None

    model_config = ConfigDict(frozen=True)

    @field_validator("size", "duration_millis", mode="wrap")
    @classmethod
    def _lenient(cls, value, handler) -> Any | None:
        try:
            return handler(value)
        except ValueError:
            return None

    @property
    def width(self) -> int | None:
        return self.size.width if self.size else None

    @property
    def height(self) -> int | None:
        return self.size.height if self.size else None

    @property
    def duration(self) -> int | None:
        if not self.duration_millis:
            return None
        return round(self.duration_millis / 1000) or None

    @field_validator("type", mode="before")
    @classmethod
    def normalize_type(cls, value: str) -> str:
        value = value.lower()
        return MediaType.PHOTO if value == "image" else value


def _escape_url(url: str) -> str:
    return url.replace("\\", "\\\\").replace(")", "\\)")


class PostSchema(BaseModel):
    user_name: Annotated[str, Field(alias="user_name")]
    screen_name: Annotated[str, Field(alias="user_screen_name")]
    post_url: Annotated[HttpUrl, Field(alias="tweetURL")]
    media_extended: Annotated[list[MediaSchema], Field(default_factory=list)]

    model_config = ConfigDict(frozen=True, populate_by_name=True)

    @property
    def caption(self) -> str:
        name = markdown_decoration.quote(self.user_name)
        handle = markdown_decoration.quote(f"@{self.screen_name}")
        url = _escape_url(str(self.post_url))
        return f"Published by {name} [{handle}]({url})"
