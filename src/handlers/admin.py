from aiogram import F, Router, types

from handlers.common import LINK_PATTERN, process_message
from utils.config import settings

router = Router(name="admin")
router.message.filter(F.from_user.id.in_(settings.admin_ids))


@router.message(F.text.regexp(LINK_PATTERN))
async def handle_admin(message: types.Message) -> None:
    if not message.text:
        return
    await process_message(message, message.text, publish=True)
