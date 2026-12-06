import time

import structlog
from structlog.contextvars import (
    bind_contextvars,
    clear_contextvars,
)
from vkbottle import BaseMiddleware


log = structlog.get_logger()


class _UpdateLogMiddleware(BaseMiddleware):
    """Привязывает к логам пользователя и пишет bot.update на каждое событие — из них строятся графики запросов.

    Ошибки хендлеров vkbottle ловит сам и пишет в лог, поэтому здесь только время и был ли подходящий хендлер.
    """

    def kind(self) -> str:
        raise NotImplementedError

    def user_id(self) -> int | None:
        raise NotImplementedError

    async def pre(self) -> None:
        clear_contextvars()
        bind_contextvars(platform="vk", user_id=self.user_id())
        self._started = time.perf_counter()

    async def post(self) -> None:
        log.info(
            "bot.update",
            kind=self.kind(),
            handled=bool(self.handlers),
            duration_ms=round((time.perf_counter() - self._started) * 1000, 1),
        )
        clear_contextvars()


class LoggingMessageMiddleware(_UpdateLogMiddleware):
    def kind(self) -> str:
        return "message"

    def user_id(self) -> int | None:
        return self.event.from_id


class LoggingRawEventMiddleware(_UpdateLogMiddleware):
    def kind(self) -> str:
        # message_event — нажатие callback-кнопки, остальные сырые события служебные.
        event_type = self.event.get("type")
        return "callback" if event_type == "message_event" else str(event_type)

    def user_id(self) -> int | None:
        return self.event.get("object", {}).get("user_id")
