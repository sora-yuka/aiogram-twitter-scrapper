import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.enums import ParseMode

from compat import accept_older_bot_api_servers
from handlers.admin import router as admin_router
from handlers.user import router as direct_router
from utils.config import settings

logging.basicConfig(level=logging.INFO, stream=sys.stdout)
log = logging.getLogger(__name__)


def build_session() -> AiohttpSession:
    if settings.bot_api_url:
        log.info("Using local bot api server at %s", settings.bot_api_url)
        accept_older_bot_api_servers()
        api = TelegramAPIServer.from_base(settings.bot_api_url, is_local=True)
        return AiohttpSession(api=api, timeout=180)
    return AiohttpSession(timeout=180)


async def main() -> None:
    dp = Dispatcher()
    bot = Bot(
        token=settings.bot_token.get_secret_value(),
        session=build_session(),
        default=DefaultBotProperties(parse_mode=ParseMode.MARKDOWN_V2),
    )
    dp.include_router(admin_router)
    dp.include_router(direct_router)

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
