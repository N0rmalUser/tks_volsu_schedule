import asyncio
from pathlib import Path

import structlog
from aiogram import F, Router
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError
from aiogram.filters import Command, CommandObject
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schedule_update import update_college_schedule, update_university_schedule
from app.common.utils import user_info
from app.core.config import config
from app.core.constants import GROUPS_SCHEDULE_PATH
from app.core.enums import UserRole
from app.services.user import UserService
from app.tg.filters import ChatTypeIdFilter
from app.tg.markups import admin as kb


router = Router()
log = structlog.get_logger()


ADMIN_CHAT = ChatTypeIdFilter(chat_type=["group", "supergroup"], chat_id=config.admin_chat_id)
TRACK_ARGS = {"start", "stop", "status"}


async def _get_topic_user(msg: Message, session: AsyncSession) -> UserService | None:
    """Возвращает пользователя, которому принадлежит топик, или отвечает админу, почему его нет."""

    if not msg.message_thread_id:
        await msg.answer("Команда работает только в топике пользователя")
        return None

    service = await UserService.from_tg_topic(session, tg_topic_id=msg.message_thread_id)
    if service is None:
        await msg.answer("Этот топик не привязан ни к одному пользователю")
    return service


@router.message(Command("menu"), ADMIN_CHAT)
async def menu_command_handler(msg: Message) -> None:
    await msg.answer("Меню админа", reply_markup=kb.admin_menu())


@router.message(Command("university"), ADMIN_CHAT)
async def university_handler(msg: Message) -> None:
    start = await msg.answer("Обновляю расписание университета...")
    try:
        await update_university_schedule()
    except Exception:
        await start.edit_text("Ошибка обновления базы данных расписания университета")
        log.exception("schedule.university_database_update_failed")
        return
    await start.edit_text("База данных расписания университета обновлена")


@router.message(Command("college"), ADMIN_CHAT)
async def college_handler(msg: Message) -> None:
    start = await msg.answer("Обновляю расписание колледжа...")
    try:
        await update_college_schedule()
    except Exception:
        await start.edit_text("Ошибка обновления базы данных расписания колледжа")
        log.exception("schedule.college_database_update_failed")
        return
    await start.edit_text("База данных расписания колледжа обновлена")


@router.message(Command("track"), ADMIN_CHAT)
async def track_command_handler(msg: Message, command: CommandObject, session: AsyncSession) -> None:
    """Включает, выключает или показывает слежение за пользователем топика."""

    action = (command.args or "").strip().lower()
    if action not in TRACK_ARGS:
        await msg.answer("Использование: /track start | stop | status")
        return

    service = await _get_topic_user(msg, session)
    if service is None:
        return

    if action != "status":
        await service.set_tg_tracking(action == "start")

    await msg.answer(f"Трекинг {'включён' if service.get_tg_tracking() else 'выключен'}")


@router.message(Command("info"), ADMIN_CHAT)
async def info_command_handler(msg: Message, session: AsyncSession) -> None:
    """Присылает информацию о пользователе топика"""

    service = await _get_topic_user(msg, session)
    if service is not None:
        await msg.answer(user_info(service), parse_mode=ParseMode.HTML)


@router.message(Command("teacher"), ADMIN_CHAT)
async def teacher_command_handler(msg: Message, session: AsyncSession) -> None:
    service = await _get_topic_user(msg, session)
    if service is not None:
        await service.set_user_role(UserRole.TEACHER)
        await msg.answer("Тип пользователя изменён на <code>teacher</code>", parse_mode=ParseMode.HTML)


@router.message(Command("student"), ADMIN_CHAT)
async def student_command_handler(msg: Message, session: AsyncSession) -> None:
    service = await _get_topic_user(msg, session)
    if service is not None:
        await service.set_user_role(UserRole.STUDENT)
        await msg.answer("Тип пользователя изменён на <code>student</code>", parse_mode=ParseMode.HTML)


@router.message(F.document, ADMIN_CHAT)
async def file_handler(msg: Message) -> None:
    """Ловит .docx-файлы с расписанием университета и сохраняет их в папку с расписанием групп."""

    file_name = Path(msg.document.file_name or "").name

    if not hasattr(msg.bot, "collected_messages"):
        msg.bot.collected_messages = []

    try:
        if file_name and Path(file_name).suffix.lower() == ".docx":
            GROUPS_SCHEDULE_PATH.mkdir(parents=True, exist_ok=True)
            await msg.bot.download(msg.document, destination=GROUPS_SCHEDULE_PATH / file_name)
            msg.bot.collected_messages.append(file_name)
        else:
            msg.bot.collected_messages.append(f"Файл {file_name} нельзя заменить")

        if hasattr(msg.bot, "send_message_task"):
            msg.bot.send_message_task.cancel()

        msg.bot.send_message_task = asyncio.create_task(send_collected_messages(msg))
    except Exception:
        log.exception("schedule.file_change_error")


async def send_collected_messages(msg: Message) -> None:
    await asyncio.sleep(5)

    if hasattr(msg.bot, "collected_messages") and msg.bot.collected_messages:
        await msg.answer("Заменил файлы:\n" + "\n".join(msg.bot.collected_messages))
        log.info("schedule.files_changed")
        del msg.bot.collected_messages


@router.message(ADMIN_CHAT)
async def topic_message_handler(msg: Message, session: AsyncSession) -> None:
    """Отправляет сообщение в личный топик пользователя"""

    if msg.text and (msg.text.startswith("/") or msg.text.startswith(".")):
        await msg.answer("Нет такой команды, но я тебя спас, не бойся")
        return

    if not msg.message_thread_id:
        return

    service = await UserService.from_tg_topic(session, tg_topic_id=msg.message_thread_id)
    if service is None:
        return

    try:
        await msg.bot.copy_message(
            chat_id=await service.get_user_id(),
            from_chat_id=msg.chat.id,
            message_id=msg.message_id,
        )
    except TelegramForbiddenError:
        await msg.reply("Не удалось отправить: пользователь заблокировал бота")
    except TelegramAPIError:
        log.exception("admin.copy_message_failed")
        await msg.reply("Не удалось отправить сообщение пользователю")
