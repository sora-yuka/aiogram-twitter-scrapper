import logging
from contextlib import suppress

from aiogram import F, Router, types
from aiogram.exceptions import TelegramAPIError, TelegramNetworkError

from services.media_sender import send_response
from services.post_client import get_post_id, media_info
from utils.config import settings

router = Router(F.from_user.id.in_(settings.admin_ids))

log = logging.getLogger(__name__)


async def process_message(message: types.Message, link: str) -> None:
    post_id = get_post_id(link)
    post = await media_info(post_id)

    if not post_id:
        await message.reply("Couldn't recognize the link.", parse_mode=None)
        return

    try:
        sent = await send_response(message, post)
    except TelegramNetworkError:
        log.warning("Telegram timeout for %s", link)
        await message.reply("Telegram timed out.", parse_mode=None)
        return
    except Exception:
        log.exception("Failed to process %s", link)
        await message.reply(
            f"Something went wrong. {post.media_extended!s}", parse_mode=None
        )
        return

    if sent:
        with suppress(TelegramAPIError):
            await message.delete()


@router.message(F.text.regexp(r"https?://(?:www\.)?(?:twitter|x)\.com/\S+"))
async def handle_link(message: types.Message) -> None:
    if not message.text:
        return
    await process_message(message, message.text)
