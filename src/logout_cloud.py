import asyncio

from aiogram import Bot

from utils.config import settings


async def main() -> None:
    bot = Bot(token=settings.bot_token.get_secret_value())
    try:
        print("Log out: ", await bot.log_out())
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
