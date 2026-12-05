import logging
from contextlib import suppress

from aiogram import types
from aiogram.exceptions import TelegramAPIError, TelegramNetworkError

from services.media_sender import send_response
from services.post_client import get_post_id, media_info
from utils.exceptions import InvalidUrlError
from utils.models import PostSchema

log = logging.getLogger(__name__)

LINK_PATTERN = r"https?://(?:www\.)?(?:twitter|x)\.com/\S+"


async def process_message(message: types.Message, link: str, *, publish: bool) -> None:
    try:
        post_id = get_post_id(link)
    except InvalidUrlError:
        await message.reply("Couldn't recognize the link.", parse_mode=None)
        return

    post: PostSchema | None = None
    try:
        post = await media_info(post_id)
        sent = await send_response(message, post, publish=publish)
    except TelegramNetworkError:
        log.warning("Telegram timeout for %s", link)
        await message.reply("Telegram timed out.", parse_mode=None)
        return
    except Exception:
        log.exception("Failed to process %s", link)
        detail = f" {post.media_extended!s}"[:500] if publish and post else ""
        await message.reply(f"Something went wrong. {detail}", parse_mode=None)
        return

    if sent and publish:
        with suppress(TelegramAPIError):
            await message.delete()
