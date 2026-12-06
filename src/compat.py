from aiogram.methods import GetMe
from aiogram.types import BotFullInfo


class _TolerantBotFullInfo(BotFullInfo):
    needs_inline_query_location: bool = False
    has_topic_sidebar: bool = False


def accept_older_bot_api_servers() -> None:
    GetMe.__returning__ = _TolerantBotFullInfo
