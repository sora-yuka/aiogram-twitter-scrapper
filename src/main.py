import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode

from handlers.admin import router as admin_router
from handlers.direct import router as direct_router
from utils.config import settings

logging.basicConfig(level=logging.INFO, stream=sys.stdout)


async def main() -> None:
    dp = Dispatcher()
    bot = Bot(
        token=settings.bot_token.get_secret_value(),
        session=AiohttpSession(timeout=180),
        default=DefaultBotProperties(parse_mode=ParseMode.MARKDOWN_V2),
    )
    dp.include_router(admin_router)
    dp.include_router(direct_router)

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
