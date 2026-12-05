from pathlib import Path
from typing import Annotated

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    bot_token: SecretStr
    video_channel_id: int | None = None
    photo_channel_id: int | None = None
    gif_channel_id: int | None = None
    admin_ids: Annotated[set[int], Field(default_factory=set)]
    api_url: Annotated[str, Field(default="https://api.vxtwitter.com/Twitter/status/")]
    request_timeout: Annotated[int, Field(default=15)]
    download_dir: Annotated[Path, Field(default=Path("~/.nsfw/video"))]

    @field_validator("download_dir")
    @classmethod
    def _expand_download_dir(cls, value: Path) -> Path:
        return value.expanduser().resolve()

    model_config = SettingsConfigDict(
        case_sensitive=False, frozenset=False, extra="ignore"
    )


settings = Settings()
