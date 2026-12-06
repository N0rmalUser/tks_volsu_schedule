from collections.abc import Awaitable, Callable
from functools import wraps
from typing import Any

import structlog
from vkbottle.bot import Message, MessageEvent

from app.clients.backend import BackendUnavailableError, create_backend_client
from app.clients.schedule_text import UNAVAILABLE_TEXT, fetch_schedule_text
from app.core.enums import Keyboard, WeekType
from app.schemas.api import DaySchedule


log = structlog.get_logger()

backend = create_backend_client("vk")


def backend_errors[**P](handler: Callable[P, Awaitable[Any]]) -> Callable[P, Awaitable[None]]:
    """Сообщает пользователю о недоступности бэкенда вместо молчаливого падения хендлера."""

    @wraps(handler)
    async def wrapper(*args: P.args, **kwargs: P.kwargs) -> None:
        try:
            await handler(*args, **kwargs)
        except BackendUnavailableError:
            log.exception("backend.unavailable")
            event = args[0] if args else None
            if isinstance(event, Message):
                await event.answer(UNAVAILABLE_TEXT)
            elif isinstance(event, MessageEvent):
                await event.show_snackbar(UNAVAILABLE_TEXT)

    return wrapper


async def fetch_schedule(
    target: Keyboard,
    value: int,
    *,
    day: int | None = None,
    week: WeekType | None = None,
) -> tuple[str, DaySchedule | None]:
    return await fetch_schedule_text(backend, target, value, day=day, week=week)
