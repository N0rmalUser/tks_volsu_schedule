from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramNetworkError,
    TelegramRetryAfter,
)
from aiogram.types import Message, TelegramObject, Update
from sqlalchemy.ext.asyncio.session import AsyncSession
from structlog.contextvars import (
    bind_contextvars,
    clear_contextvars,
)

from app.core.config import config
from app.core.enums import Platform
from app.database.session import session_scope
from app.services.user import UserService


log = structlog.get_logger()


class LoggingMiddleware:
    async def __call__(self, handler, event, data):
        clear_contextvars()

        user = data.get("event_from_user")
        bind_contextvars(
            platform="telegram",
            user_id=user.id if user else None,
        )

        try:
            return await handler(event, data)

        finally:
            clear_contextvars()


class SessionMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:

        user = data.get("event_from_user")
        chat = data.get("event_chat")

        if user is None or chat is None:
            return None

        async with session_scope() as session:
            data["session"] = session
            return await handler(event, data)


class CallbackTelegramErrorsMiddleware(BaseMiddleware):
    """Мидлварь, обрабатывающая ошибки, возникающие при ответе на колбэки в Telegram"""

    async def __call__(
        self,
        handler: Callable[[Message, dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: dict[str, Any],
    ) -> None:
        try:
            await handler(event, data)
        except TelegramBadRequest as e:
            if not any(err in str(e) for err in ["message is not modified", "query is too old"]):
                log.exception("callback.bad_request")
        except TelegramRetryAfter:
            log.exception("callback.retry_after")
        except TelegramNetworkError:
            log.exception("callback.network_error")


class TrackingMiddleware(BaseMiddleware):
    """Мидлварь, логирующая ивенты от пользователей в чат админа"""

    async def __call__(
        self,
        handler: Callable[[Update, dict[str, Any]], Awaitable[Any]],
        event: Update,
        data: dict[str, Any],
    ) -> Any:
        chat = data.get("event_chat")
        if chat is not None and chat.id == config.admin_chat_id:
            return await handler(event, data)

        user_id = int(data["event_from_user"].id)
        session: AsyncSession = data["session"]
        service = await UserService.create(session, Platform.TELEGRAM, user_id)

        if await service.get_tg_tracking():
            await self._notify_admin(event, await service.get_tg_topic_id())

        return await handler(event, data)

    @staticmethod
    async def _notify_admin(event: Update, topic_id: int | None) -> None:
        """Пересылает действие пользователя в его топик. Ошибки пересылки не мешают обработке апдейта."""

        try:
            if event.callback_query and event.callback_query.data:
                await event.bot.send_message(
                    config.admin_chat_id,
                    message_thread_id=topic_id,
                    text=event.callback_query.data,
                )
            elif event.message:
                await event.bot.forward_message(
                    config.admin_chat_id,
                    message_thread_id=topic_id,
                    from_chat_id=event.message.chat.id,
                    message_id=event.message.message_id,
                )
        except TelegramAPIError:
            log.exception("tracking.forward_failed")
