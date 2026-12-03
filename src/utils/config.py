from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    bot_token: str
    video_channel_id: int
    photo_channel_id: int
    gif_channel_id: int
    admin_ids: set[int]
    api_url: str = "https://api.vxtwitter.com/Twitter/status/"
    request_timeout: int = 15

    model_config = SettingsConfigDict(case_sensitive=False, frozenset=True)


settings = Settings()
