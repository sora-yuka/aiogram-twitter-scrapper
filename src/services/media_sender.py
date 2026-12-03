import asyncio
from collections import defaultdict
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from math import ceil
from pathlib import PurePosixPath
from urllib.parse import urlparse

from aiogram import Bot, types
from aiogram.enums import ChatAction
from aiogram.utils.chat_action import ChatActionSender
from aiogram.utils.media_group import MediaGroupBuilder

from services.post_client import get_file_size
from utils.config import settings
from utils.models import MediaSchema, MediaType, PostSchema

VIDEO_SIZE_LIMIT = 20_000_000
DOCUMENT_SIZE_LIMIT = 50_000_000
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

    def chat_id(self, media_type: MediaType) -> int | str:
        return CHANNEL_BY_TYPE.get(media_type) or self.message.chat.id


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


@asynccontextmanager
async def _status(message: types.Message, text: str) -> AsyncGenerator[None]:
    status = await message.reply(text)
    try:
        yield
    finally:
        await status.delete()


async def _send_video(d: Delivery, url: str) -> bool:
    chat_id = d.chat_id(MediaType.VIDEO)
    size = await get_file_size(url)

    if size is None or size <= VIDEO_SIZE_LIMIT:
        async with _status(d.message, "Preparing for sending, please wait..."):
            await d.bot.send_video(chat_id=chat_id, video=url, caption=d.caption)
        return True

    if size <= DOCUMENT_SIZE_LIMIT:
        async with _status(
            d.message, "File bigger than expected, please wait a bit longer..."
        ):
            document = types.URLInputFile(url=url, filename=_filename(url))
            await d.bot.send_document(
                chat_id=chat_id, document=document, caption=d.caption
            )
        return True

    await d.message.reply(f"Video is too large, use direct link:\n{url}")
    return False


async def _send_single(d: Delivery, media: MediaSchema) -> bool:
    url = str(media.url)
    if media.type is MediaType.PHOTO:
        await d.bot.send_photo(
            chat_id=d.chat_id(media.type), photo=url, caption=d.caption
        )
        return True
    elif media.type is MediaType.VIDEO:
        await _send_video(d, url)
    return False


async def _send_group(d: Delivery, items: list[MediaSchema]) -> None:
    chat_id = d.chat_id(items[0].type)

    for index, chunk in enumerate(_chunks(items)):
        builder = MediaGroupBuilder(caption=d.caption if index == 0 else None)
        for media in chunk:
            if media.type is MediaType.PHOTO:
                builder.add_photo(media=str(media.url))
            elif media.type is MediaType.VIDEO:
                builder.add_video(media=str(media.url))

        await d.bot.send_media_group(chat_id=chat_id, media=builder.build())  # type: ignore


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
            sent = await _send_video(d, str(media.url))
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
        await d.bot.send_animation(
            chat_id=chat_id,
            animation=str(gif.url),
            caption=d.caption if i == last else None,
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


async def send_response(message: types.Message, post: PostSchema) -> bool:
    if not message.bot:
        return False

    if not post.media_extended:
        await message.reply("Post has no media")
        return False

    delivery = Delivery(message, message.bot, post.caption)
    categorized = categorize_media(post.media_extended)

    for media_type in PRIORITY:
        if items := categorized.get(media_type):
            return await _send_with_action(delivery, media_type, items)
    return False
