import logging
from contextlib import suppress

from aiogram import F, Router, types
from aiogram.exceptions import TelegramAPIError

from services.media_sender import send_response
from services.post_client import get_post_id, media_info

router = Router()

log = logging.getLogger(__name__)


async def process_message(message: types.Message, link: str) -> None:
    post_id = get_post_id(link)
    if not post_id:
        await message.reply("Couldn't recognize the link.")
        return

    try:
        post = await media_info(post_id)
        sent = await send_response(post)
    except Exception:
        log.exception("Failed to process %s", link)
        await message.reply("Something went wrong.")
        return

    if sent:
        with suppress(TelegramAPIError):
            await message.delete()


@router.message(F.text.regexp(r"https?://(?:www\.)?(?:twitter|x)\.com/\S+"))
async def handle_link(message: types.Message) -> None:
    if not message.text:
        return
    await process_message(message, message.text)
