import structlog
from aiogram import Router
from aiogram.filters.chat_member_updated import KICKED, MEMBER, ChatMemberUpdatedFilter
from aiogram.types import ChatMemberUpdated

from app.core import config
from app.core.enums import Platform
from app.tg.backend import backend


router = Router()
log = structlog.get_logger()


@router.my_chat_member(ChatMemberUpdatedFilter(member_status_changed=KICKED))
async def user_blocked_bot(event: ChatMemberUpdated) -> None:
    log.info("user.bot_blocked")
    user = await backend.update_user(Platform.TELEGRAM, event.from_user.id, bot_blocked=True)

    await event.bot.send_message(
        config.telegram.admin_chat_id,
        message_thread_id=user.tg_topic_id,
        text=f"Пользователь @{event.from_user.username} заблокировал бота",
    )


@router.my_chat_member(ChatMemberUpdatedFilter(member_status_changed=MEMBER))
async def user_unblocked_bot(event: ChatMemberUpdated) -> None:
    user = await backend.update_user(Platform.TELEGRAM, event.from_user.id, bot_blocked=False)

    await event.bot.send_message(
        config.telegram.admin_chat_id,
        message_thread_id=user.tg_topic_id,
        text=f"Пользователь @{event.from_user.username} разблокировал бота",
    )
