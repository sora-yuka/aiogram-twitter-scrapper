from aiogram import Router, types
from aiogram.filters import Command

router = Router()


@router.message(Command("id"))
async def group_id(message: types.Message):
    await message.reply(f"{message.chat.id, message.chat.title}")
