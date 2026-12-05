import asyncio
import logging

import structlog
from vkbottle import Bot

from app.common.utils import init_keyboard_data
from app.core.config import config
from app.core.logging_config import setup_logging
from app.vk.handlers import admin, callback, message
from app.vk.middlewares import LoggingMessageMiddleware, LoggingRawEventMiddleware


log = structlog.get_logger()


async def main() -> None:
    setup_logging()

    await init_keyboard_data()

    vkbottle_logger = logging.getLogger("vkbottle")

    vkbottle_logger.handlers.clear()
    vkbottle_logger.propagate = True

    bot = Bot(token=config.vk_bot_token)
    bot.labeler.load(message.router)
    bot.labeler.load(callback.router)
    bot.labeler.load(admin.router)
    bot.labeler.message_view.register_middleware(LoggingMessageMiddleware)
    bot.labeler.raw_event_view.register_middleware(LoggingRawEventMiddleware)

    log.info("bot_started")
    await bot.run_polling()


if __name__ == "__main__":
    asyncio.run(main())
