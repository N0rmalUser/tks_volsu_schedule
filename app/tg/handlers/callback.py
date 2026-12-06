import asyncio

import structlog
from aiogram import F, Router
from aiogram.types import CallbackQuery

from app.core.enums import Keyboard, Platform, WeekType
from app.tg.backend import backend, fetch_schedule
from app.tg.filters import IgnoreFilter
from app.tg.markups import user as kb
from app.tg.markups.keyboard_factory import (
    ChangeCallbackFactory,
    DayCallbackFactory,
    DefaultChangeCallbackFactory,
)


router = Router()
log = structlog.get_logger()


async def _show_schedule(
    callback: CallbackQuery,
    *,
    keyboard: Keyboard,
    value: int,
    day: int | None = None,
    week: WeekType | None = None,
) -> None:
    """Заменяет сообщение расписанием с клавиатурой дней. Без day и week показывается сегодняшний день."""

    text, schedule = await fetch_schedule(keyboard, value, day=day, week=week)
    if schedule is None:
        await callback.message.edit_text(text=text)
    else:
        await callback.message.edit_text(
            text=text,
            reply_markup=kb.get_days(
                keyboard=keyboard,
                week=schedule.week_type,
                day=schedule.day_of_week,
                value=value,
            ),
        )
    await callback.answer()


@router.callback_query(DayCallbackFactory.filter(IgnoreFilter()))
async def ignore_handler(callback: CallbackQuery) -> None:
    await callback.answer("Сейчас эта неделя")


@router.callback_query(ChangeCallbackFactory.filter(IgnoreFilter()))
async def separator_handler(callback: CallbackQuery) -> None:
    """Кнопки-разделители в списках групп."""

    await callback.answer()


@router.callback_query(DayCallbackFactory.filter(F.action.in_(["day", "week"])))
async def day_handler(callback: CallbackQuery, callback_data: DayCallbackFactory) -> None:
    """Функция, обрабатывающая нажатие кнопки дня недели. Отправляет расписание на этот день для преподавателей,
    групп и аудиторий."""

    value: int = callback_data.value
    week: WeekType = callback_data.week or WeekType.ODD
    day: int = callback_data.day
    keyboard: Keyboard = callback_data.keyboard
    log.info(
        "schedule.view",
        target=keyboard,
        target_id=value,
        week=week,
        day=day,
    )

    await _show_schedule(callback, keyboard=keyboard, value=value, day=day, week=week)


@router.callback_query(ChangeCallbackFactory.filter(F.action == "room"))
async def room_handler(callback: CallbackQuery, callback_data: ChangeCallbackFactory) -> None:
    log.info("schedule.target_selected", target=callback_data.action, value=callback_data.value)
    await _show_schedule(callback, keyboard=Keyboard.ROOM, value=callback_data.value)


@router.callback_query(ChangeCallbackFactory.filter(F.action.in_(["group", "teacher"])))
async def group_teacher_handler(callback: CallbackQuery, callback_data: ChangeCallbackFactory) -> None:
    """Функция, обрабатывающая нажатие кнопок группы и преподавателя. Отправляет расписание на этот день для группы или
    преподавателя. Если преподаватель является студентом (переменная STUDENTS в .env), отправляет расписание его групп,
    смешанное с занятиями, которые он сам проводит"""

    value: int = callback_data.value
    is_teacher = callback_data.action == "teacher"
    field = "teacher_id" if is_teacher else "group_id"

    log.info("schedule.target_selected", target=callback_data.action, value=value)
    await asyncio.gather(
        backend.update_user(Platform.TELEGRAM, callback.from_user.id, **{field: value}),
        _show_schedule(callback, keyboard=Keyboard.TEACHER if is_teacher else Keyboard.STUDENT, value=value),
    )


@router.callback_query(DefaultChangeCallbackFactory.filter(F.action.in_(["default_teacher", "default_group"])))
async def default_handler(callback: CallbackQuery, callback_data: DefaultChangeCallbackFactory) -> None:
    """Устанавливает или сбрасывает (value=0) преподавателя или группу по умолчанию."""

    target = "teacher" if callback_data.action == "default_teacher" else "group"
    value: int = callback_data.value
    log.info(
        "settings.default_changed",
        target=target,
        target_id=value,
    )

    user = await backend.update_user(
        Platform.TELEGRAM, callback.from_user.id, **{f"default_{target}_id": value or None}
    )

    if not value:
        text = "Выбор по умолчанию удалён"
    elif target == "teacher" and user.default_teacher:
        text = f"Преподаватель по умолчанию изменён на {user.default_teacher.name}"
    elif user.default_group:
        text = f"Группа по умолчанию изменена на {user.default_group.name}"
    else:
        text = "Выбор по умолчанию изменён"

    await callback.message.edit_text(text)
    await callback.answer()
