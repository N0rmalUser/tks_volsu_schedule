from aiogram import MagicFilter, types
from aiogram.filters import BaseFilter


class ChatTypeIdFilter(BaseFilter):
    """Фильтр, проверяющий тип чата и id, если указан, и возвращающий True или False"""

    def __init__(self, chat_type: list[str], chat_id: int | None = None) -> None:
        self.chat_id = chat_id
        self.chat_type = chat_type

    async def __call__(self, message: types.Message) -> bool:
        if message.from_user is None or message.from_user.is_bot:
            return False
        if message.chat.type not in self.chat_type:
            return False
        return self.chat_id is None or message.chat.id == self.chat_id


class IgnoreFilter(MagicFilter):
    def resolve(self, factory) -> bool:
        return bool(factory.action) and factory.action.startswith("ignore")
