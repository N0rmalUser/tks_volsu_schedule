import asyncio
import logging

import structlog
from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.fsm.storage.memory import MemoryStorage

from app.clients.telemetry import start_telemetry, stop_telemetry
from app.core import config
from app.core.logging_config import setup_logging
from app.tg import middlewares
from app.tg.backend import backend
from app.tg.handlers import (
    admin as admin_message,
    callback as user_callback,
    message as user_message,
    status as user_status,
)


log = structlog.get_logger()


async def main() -> None:
    setup_logging("telegram")

    aiogram_logger = logging.getLogger("aiogram.event")
    aiogram_logger.setLevel(logging.WARNING)

    session = AiohttpSession()
    bot = Bot(token=config.telegram.tg_bot_token.get_secret_value(), session=session)
    dp = Dispatcher(storage=MemoryStorage())

    dp.include_routers(
        user_callback.router,
        user_message.router,
        user_status.router,
        admin_message.router,
    )
    dp.update.middleware(middlewares.LoggingMiddleware())
    dp.update.middleware(middlewares.BackendErrorsMiddleware())
    dp.update.middleware(middlewares.UserMiddleware())
    dp.callback_query.middleware(middlewares.CallbackTelegramErrorsMiddleware())

    log.info("bot_started", backend_url=config.api.backend_url)
    telemetry = start_telemetry(backend)
    await bot.delete_webhook(drop_pending_updates=True)
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types(), polling_timeout=60)
    finally:
        await stop_telemetry(telemetry)
        await backend.close()


if __name__ == "__main__":
    asyncio.run(main())
