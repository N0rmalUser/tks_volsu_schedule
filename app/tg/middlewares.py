import time
from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.dispatcher.event.bases import UNHANDLED
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramNetworkError,
    TelegramRetryAfter,
)
from aiogram.types import Message, Update
from structlog.contextvars import (
    bind_contextvars,
    clear_contextvars,
)

from app.clients.backend import BackendUnavailableError
from app.clients.schedule_text import UNAVAILABLE_TEXT
from app.core import config
from app.core.enums import Platform
from app.tg.backend import backend


log = structlog.get_logger()


class LoggingMiddleware:
    """Привязывает к логам пользователя и пишет bot.update на каждый апдейт — из них строятся графики запросов."""

    async def __call__(self, handler, event: Update, data):
        clear_contextvars()

        user = data.get("event_from_user")
        chat = data.get("event_chat")
        bind_contextvars(
            platform="telegram",
            user_id=user.id if user else None,
        )

        kind = _update_kind(event)
        if chat is not None and chat.id == config.telegram.admin_chat_id:
            kind = "admin"

        started = time.perf_counter()
        result, failed = UNHANDLED, True
        try:
            result = await handler(event, data)
            failed = False
            return result
        finally:
            log.info(
                "bot.update",
                kind=kind,
                handled=result is not UNHANDLED,
                failed=failed,
                duration_ms=round((time.perf_counter() - started) * 1000, 1),
            )
            clear_contextvars()


def _update_kind(event: Update) -> str:
    """message и callback — запросы пользователя; остальное (my_chat_member и т. п.) — служебные апдейты."""

    kind = event.event_type
    return "callback" if kind == "callback_query" else kind


class BackendErrorsMiddleware(BaseMiddleware):
    """Если бэкенд недоступен, сообщает об этом пользователю вместо молчаливого падения хендлера."""

    async def __call__(
        self,
        handler: Callable[[Update, dict[str, Any]], Awaitable[Any]],
        event: Update,
        data: dict[str, Any],
    ) -> Any:
        try:
            return await handler(event, data)
        except BackendUnavailableError:
            log.exception("backend.unavailable")
            try:
                if event.callback_query is not None:
                    await event.callback_query.answer(UNAVAILABLE_TEXT, show_alert=True)
                elif event.message is not None:
                    await event.message.answer(UNAVAILABLE_TEXT)
            except TelegramAPIError:
                log.exception("backend.unavailable_notify_failed")
            return None


class UserMiddleware(BaseMiddleware):
    """Регистрирует пользователя на бэкенде и кладёт его в data["user"].

    Если у пользователя включено слежение, пересылает его действия в топик админского чата.
    В админском чате пользователя не подгружает: там команды относятся к пользователю топика.
    """

    async def __call__(
        self,
        handler: Callable[[Update, dict[str, Any]], Awaitable[Any]],
        event: Update,
        data: dict[str, Any],
    ) -> Any:
        from_user = data.get("event_from_user")
        chat = data.get("event_chat")

        if from_user is None or chat is None:
            return None

        if chat.id == config.telegram.admin_chat_id:
            return await handler(event, data)

        user = await backend.ensure_user(Platform.TELEGRAM, from_user.id)
        data["user"] = user

        if user.tg_tracking:
            await self._notify_admin(event, user.tg_topic_id)

        return await handler(event, data)

    @staticmethod
    async def _notify_admin(event: Update, topic_id: int | None) -> None:
        """Пересылает действие пользователя в его топик. Ошибки пересылки не мешают обработке апдейта."""

        try:
            if event.callback_query and event.callback_query.data:
                await event.bot.send_message(
                    config.telegram.admin_chat_id,
                    message_thread_id=topic_id,
                    text=event.callback_query.data,
                )
            elif event.message:
                await event.bot.forward_message(
                    config.telegram.admin_chat_id,
                    message_thread_id=topic_id,
                    from_chat_id=event.message.chat.id,
                    message_id=event.message.message_id,
                )
        except TelegramAPIError:
            log.exception("tracking.forward_failed")


class CallbackTelegramErrorsMiddleware(BaseMiddleware):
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
