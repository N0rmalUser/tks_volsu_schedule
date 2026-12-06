from collections.abc import Callable

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.core.constants import DAYS_SHORT
from app.core.enums import Keyboard, WeekType
from app.schemas.api import Directory
from app.tg.markups.keyboard_factory import ChangeCallbackFactory, DayCallbackFactory, DefaultChangeCallbackFactory


def student_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Расписание на сегодня")],
            [KeyboardButton(text="Группы"), KeyboardButton(text="Преподаватели")],
        ],
        resize_keyboard=True,
    )


def teacher_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Расписание на сегодня")],
            [
                KeyboardButton(text="Группы"),
                KeyboardButton(text="Преподаватели"),
                KeyboardButton(text="Кабинеты"),
            ],
        ],
        resize_keyboard=True,
    )


def _groups_keyboard(
    directory: Directory,
    group_callback: Callable[[int], CallbackData],
    last_button: tuple[str, CallbackData] | None = None,
) -> InlineKeyboardMarkup:
    """Строит клавиатуру групп в порядке из конфига. Разделитель («-» в конфиге) превращается в пустую кнопку.

    Если передана last_button, она добавляется отдельной строкой в конце.
    """

    builder = InlineKeyboardBuilder()

    names = {group.id: group.name for group in directory.groups}

    for group_id in directory.group_layout:
        if group_id is None:
            builder.button(text="-", callback_data=ChangeCallbackFactory(action="ignore", value=0))
        else:
            builder.button(text=names[group_id], callback_data=group_callback(group_id))

    builder.adjust(3)

    if last_button is not None:
        rows = [len(row) for row in builder.as_markup().inline_keyboard]
        text, callback_data = last_button
        builder.button(text=text, callback_data=callback_data)
        builder.adjust(*rows, 1)

    return builder.as_markup()


def get_teachers(directory: Directory) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for teacher in directory.teachers:
        if not teacher.is_teacher:
            continue
        builder.button(
            text=teacher.name,
            callback_data=ChangeCallbackFactory(action="teacher", value=teacher.id),
        )
    builder.adjust(2)
    return builder.as_markup()


def get_groups(directory: Directory) -> InlineKeyboardMarkup:
    return _groups_keyboard(directory, lambda group_id: ChangeCallbackFactory(action="group", value=group_id))


def get_rooms(directory: Directory) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for room in directory.rooms:
        builder.button(
            text=room.name,
            callback_data=ChangeCallbackFactory(action="room", value=room.id),
        )
    builder.adjust(3)
    return builder.as_markup()


def get_default_teachers(directory: Directory) -> InlineKeyboardMarkup:
    """Вместе с сотрудниками-студентами."""

    builder = InlineKeyboardBuilder()
    for teacher in directory.teachers:
        builder.button(
            text=teacher.name,
            callback_data=DefaultChangeCallbackFactory(action="default_teacher", value=teacher.id),
        )
    builder.button(
        text="Очистить",
        callback_data=DefaultChangeCallbackFactory(action="default_teacher", value=0),
    )
    builder.adjust(2)
    return builder.as_markup()


def get_default_groups(directory: Directory) -> InlineKeyboardMarkup:
    return _groups_keyboard(
        directory,
        lambda group_id: DefaultChangeCallbackFactory(action="default_group", value=group_id),
        last_button=("Очистить", DefaultChangeCallbackFactory(action="default_group", value=0)),
    )


def get_days(keyboard: Keyboard, week: WeekType, day: int, value: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    for day_enum, day_short in DAYS_SHORT.items():
        builder.button(
            text=day_short,
            callback_data=DayCallbackFactory(
                action="day",
                keyboard=keyboard,
                day=day_enum.value,
                week=week,
                value=value,
            ),
        )

    if week == WeekType.ODD:
        active_week_text, next_week, next_week_text = "✅ Числитель", WeekType.EVEN, "Знаменатель ➡️"
    elif week == WeekType.EVEN:
        active_week_text, next_week, next_week_text = "✅ Знаменатель", WeekType.ODD, "Числитель ➡️"
    else:
        active_week_text, next_week, next_week_text = "Неизвестная неделя", week, "Неизвестная неделя"

    builder.button(
        text=active_week_text,
        callback_data=DayCallbackFactory(action="ignore", value=0),
    )
    builder.button(
        text=next_week_text,
        callback_data=DayCallbackFactory(
            action="week",
            keyboard=keyboard,
            week=next_week,
            day=day,
            value=value,
        ),
    )

    builder.adjust(3)
    return builder.as_markup()
