from enum import StrEnum
from typing import Annotated

from aiogram.utils.text_decorations import markdown_decoration
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


class MediaType(StrEnum):
    PHOTO = "photo"
    VIDEO = "video"
    GIF = "gif"


class MediaSchema(BaseModel):
    type: MediaType
    url: HttpUrl

    model_config = ConfigDict(frozen=True)

    @field_validator("type", mode="before")
    @classmethod
    def normalize_type(cls, v: str) -> str:
        v = v.lower()
        return MediaType.PHOTO if v == "image" else v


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
        return f"Published by {name} [@{handle}]({url})"
