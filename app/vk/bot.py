import asyncio
import logging

import structlog
from vkbottle import Bot

from app.clients.telemetry import start_telemetry, stop_telemetry
from app.core import config
from app.core.logging_config import setup_logging
from app.vk.backend import backend
from app.vk.handlers import admin, callback, message
from app.vk.middlewares import LoggingMessageMiddleware, LoggingRawEventMiddleware


log = structlog.get_logger()


async def main() -> None:
    setup_logging("vk")

    vkbottle_logger = logging.getLogger("vkbottle")

    vkbottle_logger.handlers.clear()
    vkbottle_logger.propagate = True

    bot = Bot(token=config.vk.vk_bot_token.get_secret_value())
    bot.labeler.load(message.router)
    bot.labeler.load(callback.router)
    bot.labeler.load(admin.router)
    bot.labeler.message_view.register_middleware(LoggingMessageMiddleware)
    bot.labeler.raw_event_view.register_middleware(LoggingRawEventMiddleware)

    log.info("bot_started", backend_url=config.api.backend_url)
    telemetry = start_telemetry(backend)
    try:
        await bot.run_polling()
    finally:
        await stop_telemetry(telemetry)
        await backend.close()


if __name__ == "__main__":
    asyncio.run(main())
