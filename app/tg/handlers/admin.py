import asyncio
from io import BytesIO
from pathlib import Path

import structlog
from aiogram import F, Router
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from app.clients.backend import BackendError, BackendUnavailableError
from app.core import config
from app.core.enums import UserRole
from app.schemas.api import UserOut
from app.tg.backend import backend
from app.tg.filters import ChatTypeIdFilter
from app.tg.markups import admin as kb
from app.tg.user_info import user_info


router = Router()
log = structlog.get_logger()


ADMIN_CHAT = ChatTypeIdFilter(chat_type=["group", "supergroup"], chat_id=config.telegram.admin_chat_id)
TRACK_ARGS = {"start", "stop", "status"}


async def _get_topic_user(msg: Message) -> UserOut | None:
    """Возвращает пользователя, которому принадлежит топик, или отвечает админу, почему его нет."""

    if not msg.message_thread_id:
        await msg.answer("Команда работает только в топике пользователя")
        return None

    user = await backend.user_by_tg_topic(msg.message_thread_id)
    if user is None:
        await msg.answer("Этот топик не привязан ни к одному пользователю")
    return user


@router.message(Command("menu"), ADMIN_CHAT)
async def menu_command_handler(msg: Message) -> None:
    await msg.answer("Меню админа", reply_markup=kb.admin_menu())


@router.message(Command("university"), ADMIN_CHAT)
async def university_handler(msg: Message) -> None:
    start = await msg.answer("Обновляю расписание университета...")
    try:
        result = await backend.import_university()
    except BackendError, BackendUnavailableError:
        await start.edit_text("Ошибка обновления базы данных расписания университета")
        log.exception("schedule.university_database_update_failed")
        return
    await start.edit_text(f"База данных расписания университета обновлена, пар: {result.rows}")


@router.message(Command("college"), ADMIN_CHAT)
async def college_handler(msg: Message) -> None:
    start = await msg.answer("Обновляю расписание колледжа...")
    try:
        result = await backend.import_college()
    except BackendError, BackendUnavailableError:
        await start.edit_text("Ошибка обновления базы данных расписания колледжа")
        log.exception("schedule.college_database_update_failed")
        return
    await start.edit_text(f"База данных расписания колледжа обновлена, пар: {result.rows}")


@router.message(Command("track"), ADMIN_CHAT)
async def track_command_handler(msg: Message, command: CommandObject) -> None:
    """Включает, выключает или показывает слежение за пользователем топика."""

    action = (command.args or "").strip().lower()
    if action not in TRACK_ARGS:
        await msg.answer("Использование: /track start | stop | status")
        return

    user = await _get_topic_user(msg)
    if user is None:
        return

    if action != "status":
        user = await backend.update_user(user.platform, user.platform_user_id, tg_tracking=action == "start")

    await msg.answer(f"Трекинг {'включён' if user.tg_tracking else 'выключен'}")


@router.message(Command("info"), ADMIN_CHAT)
async def info_command_handler(msg: Message) -> None:
    user = await _get_topic_user(msg)
    if user is not None:
        await msg.answer(user_info(user), parse_mode=ParseMode.HTML)


@router.message(Command("teacher"), ADMIN_CHAT)
async def teacher_command_handler(msg: Message) -> None:
    user = await _get_topic_user(msg)
    if user is not None:
        await backend.update_user(user.platform, user.platform_user_id, role=UserRole.TEACHER)
        await msg.answer("Тип пользователя изменён на <code>teacher</code>", parse_mode=ParseMode.HTML)


@router.message(Command("student"), ADMIN_CHAT)
async def student_command_handler(msg: Message) -> None:
    user = await _get_topic_user(msg)
    if user is not None:
        await backend.update_user(user.platform, user.platform_user_id, role=UserRole.STUDENT)
        await msg.answer("Тип пользователя изменён на <code>student</code>", parse_mode=ParseMode.HTML)


@router.message(F.document, ADMIN_CHAT)
async def file_handler(msg: Message) -> None:
    """Ловит .docx-файлы с расписанием университета и загружает их на бэкенд."""

    file_name = Path(msg.document.file_name or "").name

    if not hasattr(msg.bot, "collected_messages"):
        msg.bot.collected_messages = []

    try:
        if file_name and Path(file_name).suffix.lower() == ".docx":
            content = BytesIO()
            await msg.bot.download(msg.document, destination=content)
            await backend.upload_university_file(file_name, content.getvalue())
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
async def topic_message_handler(msg: Message) -> None:
    if msg.text and (msg.text.startswith("/") or msg.text.startswith(".")):
        await msg.answer("Нет такой команды, но я тебя спас, не бойся")
        return

    if not msg.message_thread_id:
        return

    user = await backend.user_by_tg_topic(msg.message_thread_id)
    if user is None:
        return

    try:
        await msg.bot.copy_message(
            chat_id=user.platform_user_id,
            from_chat_id=msg.chat.id,
            message_id=msg.message_id,
        )
    except TelegramForbiddenError:
        await msg.reply("Не удалось отправить: пользователь заблокировал бота")
    except TelegramAPIError:
        log.exception("admin.copy_message_failed")
        await msg.reply("Не удалось отправить сообщение пользователю")
