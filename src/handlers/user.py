from aiogram import F, Router, types

from handlers.common import LINK_PATTERN, process_message

router = Router(name="direct")


@router.message(F.text.regexp(LINK_PATTERN))
async def handle_user(message: types.Message) -> None:
    if not message.text:
        return
    await process_message(message, message.text, publish=False)


@router.message(F.chat.type == "private")
async def hint(message: types.Message) -> None:
    await message.answer(
        "Send me a link to a post on X (twitter.com or x.com).", parse_mode=None
    )
