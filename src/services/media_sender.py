import asyncio
import logging
from collections import defaultdict
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from math import ceil
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import urlparse

import aiohttp
from aiogram import Bot, types
from aiogram.enums import ChatAction
from aiogram.exceptions import TelegramBadRequest
from aiogram.utils.chat_action import ChatActionSender
from aiogram.utils.media_group import MediaGroupBuilder

from services.downloader import download_video
from services.post_client import get_file_size
from utils.config import settings
from utils.models import MediaSchema, MediaType, PostSchema

log = logging.getLogger(__name__)

_URL_FETCH_ERRORS = (
    "failed to get HTTP URL content",
    "wrong file identifier",
    "wrong type of the web page content",
    "WEBPAGE_CURL_FAILED",
    "WEBPAGE_MEDIA_EMPTY",
)

LOCAL_API = settings.bot_api_url

UPLOAD_TIMEOUT = 1800 if LOCAL_API else 600
DEFAULT_TIMEOUT = 60

VIDEO_SIZE_LIMIT = 20_000_000
UPLOAD_SIZE_LIMIT = 2_000_000_000 if LOCAL_API else 50_000_000
MAX_GROUP_SIZE = 10

CHANNEL_BY_TYPE: dict[MediaType, int | str | None] = {
    MediaType.VIDEO: settings.video_channel_id,
    MediaType.PHOTO: settings.photo_channel_id,
    MediaType.GIF: settings.gif_channel_id,
}

ACTION_BY_TYPE = {
    MediaType.VIDEO: ChatAction.UPLOAD_VIDEO,
    MediaType.PHOTO: ChatAction.UPLOAD_PHOTO,
    MediaType.GIF: ChatAction.UPLOAD_VIDEO,
}

PRIORITY = (MediaType.PHOTO, MediaType.VIDEO, MediaType.GIF)


@dataclass(frozen=True)
class Delivery:
    message: types.Message
    bot: Bot
    caption: str
    publish: bool = False

    def chat_id(self, media_type: MediaType) -> int | str:
        if self.publish:
            return CHANNEL_BY_TYPE.get(media_type) or self.message.chat.id
        return self.message.chat.id


def categorize_media(
    media_list: list[MediaSchema],
) -> dict[MediaType, list[MediaSchema]]:
    categorized = defaultdict(list)
    for media in media_list:
        categorized[media.type].append(media)
    return categorized


def _filename(url: str) -> str:
    return PurePosixPath(urlparse(url).path).name or "file"


def _chunks(items: list[MediaSchema]) -> list[list[MediaSchema]]:
    n_chunks = ceil(len(items) / MAX_GROUP_SIZE)
    size = ceil(len(items) / n_chunks)
    return [items[i : i + size] for i in range(0, len(items), size)]


def _as_file(url: str) -> types.URLInputFile:
    return types.URLInputFile(url, filename=_filename(url))


def _is_url_fetch_error(err: TelegramBadRequest) -> bool:
    return any(msg in str(err) for msg in _URL_FETCH_ERRORS)


async def _send_with_fallback(send, url: str) -> Any:
    try:
        return await send(url, DEFAULT_TIMEOUT)
    except TelegramBadRequest as err:
        if not _is_url_fetch_error(err):
            raise
        log.warning("Telegram couldn't fetch %s, uploading directly", url)
        return await send(_as_file(url), UPLOAD_TIMEOUT)


@asynccontextmanager
async def _status(message: types.Message, text: str) -> AsyncGenerator[None]:
    status = await message.reply(text, parse_mode=None)
    try:
        yield
    finally:
        await status.delete()


def _video_meta(media: MediaSchema) -> dict[str, Any]:
    meta = {}
    if media.width and media.height:
        meta["width"], meta["height"] = media.width, media.height
    if media.duration:
        meta["duration"] = media.duration
    return meta


async def _send_video(d: Delivery, media: MediaSchema) -> bool:
    url = str(media.url)
    chat_id = d.chat_id(MediaType.VIDEO)
    size = await get_file_size(url)

    if size is None or size <= VIDEO_SIZE_LIMIT:
        async with _status(d.message, "Preparing for sending, please wait..."):
            await _send_with_fallback(
                lambda m, t: d.bot.send_video(
                    chat_id=chat_id,
                    video=m,
                    caption=d.caption,
                    request_timeout=t,
                    **_video_meta(media),
                ),
                url,
            )
        return True

    if size <= UPLOAD_SIZE_LIMIT:
        async with _status(
            d.message, "File bigger than expected, please wait a bit longer..."
        ):
            await d.bot.send_document(
                chat_id=chat_id,
                document=_as_file(url),
                caption=d.caption,
                request_timeout=UPLOAD_TIMEOUT,
                **_video_meta(media),
            )
        return True

    if d.publish:
        await _save_locally(d, url)
    else:
        await d.message.reply(
            f"Video is too large, use direct link:\n{url}", parse_mode=None
        )
    return False


async def _save_locally(d: Delivery, url: str) -> bool:
    try:
        async with _status(d.message, "Video is too large, saving it locally"):
            path = await download_video(url)
    except aiohttp.ClientError, TimeoutError, OSError:
        log.exception("Failed to save %s locally", url)
        await d.message.reply(
            f"Video is too large and saving failed, use direct link:\n{url}",
            parse_mode=None,
        )
        return False

    await d.message.reply(
        f"Video is too large for Telegram, saved to\n{path}", parse_mode=None
    )

    return True


async def _send_single(d: Delivery, media: MediaSchema) -> bool:
    url = str(media.url)
    if media.type is MediaType.PHOTO:
        await _send_with_fallback(
            lambda m, t: d.bot.send_photo(
                chat_id=d.chat_id(media.type),
                photo=m,
                caption=d.caption,
                request_timeout=t,
            ),
            url,
        )
        return True
    elif media.type is MediaType.VIDEO:
        return await _send_video(d, media)
    return False


def _build_group(chunk: list[MediaSchema], caption: str | None, wrap: Any):
    builder = MediaGroupBuilder(caption=caption)

    for media in chunk:
        src = wrap(str(media.url))
        if media.type is MediaType.PHOTO:
            builder.add_photo(media=src)
        elif media.type is MediaType.VIDEO:
            builder.add_video(media=src)
    return builder.build()


async def _send_group(d: Delivery, items: list[MediaSchema]) -> None:
    chat_id = d.chat_id(items[0].type)
    as_file = lambda u: types.URLInputFile(u, filename=_filename(u))

    for index, chunk in enumerate(_chunks(items)):
        caption = d.caption if index == 0 else None
        try:
            await d.bot.send_media_group(
                chat_id=chat_id,
                media=_build_group(chunk, caption, str),  # type: ignore
            )
        except TelegramBadRequest as err:
            if not _is_url_fetch_error(err):
                raise
            log.warning("Telegram couldn't fetch album media, uploading directly")
            await d.bot.send_media_group(
                chat_id=chat_id,
                media=_build_group(chunk, caption, as_file),  # type: ignore
                request_timeout=UPLOAD_TIMEOUT,
            )


async def _split_oversized(
    items: list[MediaSchema],
) -> tuple[list[MediaSchema], list[MediaSchema]]:
    async def fits(media: MediaSchema) -> bool:
        size = await get_file_size(str(media.url))
        return size is None or size <= VIDEO_SIZE_LIMIT

    flags = await asyncio.gather(*(fits(m) for m in items))
    normal = [m for m, ok in zip(items, flags) if ok]
    oversized = [m for m, ok in zip(items, flags) if not ok]
    return normal, oversized


async def _send_batch(d: Delivery, items: list[MediaSchema]) -> bool:
    all_sent = True

    if items[0].type is MediaType.VIDEO:
        items, oversized = await _split_oversized(items)
        for media in oversized:
            sent = await _send_video(d, media)
            all_sent = all_sent and sent
        if not items:
            return all_sent

    if len(items) == 1:
        sent = await _send_single(d, items[0])
        return all_sent and sent

    await _send_group(d, items)
    return all_sent


async def _send_gifs(d: Delivery, gifs: list[MediaSchema]) -> bool:
    chat_id = d.chat_id(MediaType.GIF)
    last = len(gifs) - 1
    for i, gif in enumerate(gifs):
        await _send_with_fallback(
            lambda m, t, idx=i: d.bot.send_animation(
                chat_id=chat_id,
                animation=m,
                caption=d.caption if idx == last else None,
                request_timeout=t,
            ),
            str(gif.url),
        )
    return True


async def _send_with_action(
    d: Delivery, media_type: MediaType, items: list[MediaSchema]
) -> bool:
    async with ChatActionSender(
        chat_id=d.message.chat.id, bot=d.bot, action=ACTION_BY_TYPE[media_type]
    ):
        if media_type is MediaType.GIF:
            return await _send_gifs(d, items)
        else:
            return await _send_batch(d, items)


async def send_response(
    message: types.Message, post: PostSchema, *, publish: bool = False
) -> bool:
    if not message.bot:
        return False

    if not post.media_extended:
        await message.reply("Post has no media", parse_mode=None)
        return False

    delivery = Delivery(message, message.bot, post.caption, publish)
    categorized = categorize_media(post.media_extended)

    for media_type in PRIORITY:
        if items := categorized.get(media_type):
            return await _send_with_action(delivery, media_type, items)
    return False
