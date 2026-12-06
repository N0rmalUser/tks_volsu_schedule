from html import escape

import structlog
from aiogram import F, Router
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from app.core import config
from app.core.enums import Keyboard, Platform, UserRole
from app.schemas.api import UserOut
from app.tg.backend import backend, fetch_schedule
from app.tg.filters import ChatTypeIdFilter
from app.tg.markups import user as kb
from app.tg.markups.admin import admin_menu


router = Router()
log = structlog.get_logger()

PRIVATE = ChatTypeIdFilter(chat_type=["private"])

TEACHER_HELP_TEXT = """
Привет, это бот расписания кафедры ТКС!

Кнопка «Расписание на сегодня» показывает расписание на сегодня для выбранного преподавателя.
Кнопки «Группы», «Преподаватели» и «Кабинеты» открывают соответствующие меню выбора.
Команда /default задаёт преподавателя по умолчанию.

✅ показывает выбранную неделю, для смены недели нажмите кнопку с ➡️

Для связи с администратором при ошибках или изменениях в расписании используйте команду /admin и опишите проблему.
"""

STUDENT_HELP_TEXT = """
Привет, это бот расписания кафедры ТКС!

Кнопка «Расписание на сегодня» показывает расписание на сегодня для выбранной группы.
Кнопки «Группы» и «Преподаватели» открывают соответствующие меню выбора.
Команда /default задаёт группу по умолчанию.

✅ показывает выбранную неделю, для смены недели нажмите кнопку с ➡️

Для связи с администратором при ошибках или изменениях в расписании используйте команду /admin и опишите проблему.
Донаты принимаются вкусняшками в 1-19М
"""


@router.message(CommandStart(), PRIVATE)
async def start_handler(msg: Message, user: UserOut) -> None:
    log.info("command.start")

    if not user.tg_topic_id:
        if msg.from_user.username:
            topic_name = f"{msg.from_user.username} {msg.from_user.id}"
        else:
            topic_name = f"{msg.from_user.full_name} {msg.from_user.id}"
        result = await msg.bot.create_forum_topic(config.telegram.admin_chat_id, topic_name)
        topic_id = result.message_thread_id

        user = await backend.update_user(Platform.TELEGRAM, msg.from_user.id, tg_topic_id=topic_id)
        username = f"@{msg.from_user.username}" if msg.from_user.username else "нет"
        user_info = (
            f"Пользователь: <code>{escape(msg.from_user.full_name)}</code>\n"
            f"ID: <code>{msg.from_user.id}</code>\n"
            f"Username: {username}\n"
            f"Тип пользователя: {user.role}"
        )
        await msg.bot.send_message(
            config.telegram.admin_chat_id,
            message_thread_id=topic_id,
            text=user_info,
            reply_markup=admin_menu(),
            parse_mode=ParseMode.HTML,
        )
        log.info("user.topic_created")

    directory = await backend.directory()
    is_teacher = user.role == UserRole.TEACHER

    menu = kb.teacher_menu() if is_teacher else kb.student_menu()
    keyboard = kb.get_teachers(directory) if is_teacher else kb.get_groups(directory)

    await msg.answer(
        f"Привет, {msg.from_user.full_name}\n",
        reply_markup=menu,
    )
    await msg.answer("Выбери себя в списке", reply_markup=keyboard)


@router.message(Command("help"), PRIVATE)
async def help_handler(msg: Message, user: UserOut) -> None:
    log.info("command.help")
    await msg.answer(TEACHER_HELP_TEXT if user.role == UserRole.TEACHER else STUDENT_HELP_TEXT)


@router.message(Command("admin"), PRIVATE)
async def admin_handler(msg: Message, user: UserOut) -> None:
    """Пересылает сообщение админу и включает слежку за действиями пользователя."""

    log.info("command.admin")
    await backend.update_user(Platform.TELEGRAM, msg.from_user.id, tg_tracking=True)

    await msg.forward(chat_id=config.telegram.admin_chat_id, message_thread_id=user.tg_topic_id)
    await msg.answer("Модератор скоро напишет вам, ожидайте. Пока можете описать проблему.")


@router.message(Command("default"), PRIVATE)
async def default_handler(msg: Message, user: UserOut) -> None:
    directory = await backend.directory()

    if user.role == UserRole.TEACHER:
        await msg.answer("Выберите себя из списка", reply_markup=kb.get_default_teachers(directory))
    else:
        await msg.answer("Выберите себя из списка", reply_markup=kb.get_default_groups(directory))


@router.message(F.text == "Расписание на сегодня", PRIVATE)
async def schedule_handler(msg: Message, user: UserOut) -> None:
    is_teacher = user.role == UserRole.TEACHER

    if not user.default_id:
        await msg.answer(
            f"Сначала выберите {'ФИО преподавателя' if is_teacher else 'группу'}, нажав на соответствующую кнопку.",
        )
        return

    keyboard = Keyboard.TEACHER if is_teacher else Keyboard.STUDENT
    text, schedule = await fetch_schedule(keyboard, user.default_id)
    if schedule is None:
        await msg.answer(text)
        return

    log.info(
        "schedule.view",
        target=user.role,
        target_id=user.default_id,
        week=schedule.week_type,
        day=schedule.day_of_week,
    )
    await msg.answer(
        text,
        reply_markup=kb.get_days(
            keyboard=keyboard,
            week=schedule.week_type,
            day=schedule.day_of_week,
            value=user.default_id,
        ),
    )


@router.message(F.text == "Кабинеты", PRIVATE)
async def rooms_handler(msg: Message) -> None:
    await msg.answer("Выберите кабинет", reply_markup=kb.get_rooms(await backend.directory()))


@router.message(F.text == "Группы", PRIVATE)
async def groups_handler(msg: Message) -> None:
    await msg.answer("Выберите группу", reply_markup=kb.get_groups(await backend.directory()))


@router.message(F.text == "Преподаватели", PRIVATE)
async def teachers_handler(msg: Message) -> None:
    await msg.answer("Выберите преподавателя", reply_markup=kb.get_teachers(await backend.directory()))


@router.message(F.text, PRIVATE)
async def text_handler(msg: Message, user: UserOut) -> None:
    if not user.tg_tracking:
        log.warning(
            "unknown_text_received",
            text=msg.text[:100],
        )
        await msg.answer("Я не знаю такой команды")


@router.message(PRIVATE)
async def other_handler(msg: Message, user: UserOut) -> None:
    if not user.tg_tracking:
        log.warning(
            "unsupported_message_type",
            content_type=msg.content_type,
        )
        await msg.answer("Я тебя не понимаю, буковы пиши!")
