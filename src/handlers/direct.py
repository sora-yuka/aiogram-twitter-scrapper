from aiogram import Router, types

router = Router()


@router.message()
async def return_my_id(message: types.Message) -> None:
    await message.answer(f"My id {message.from_user.id}")  # type: ignore
