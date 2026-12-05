from collections.abc import Callable

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.common.utils import keyboard_data
from app.core.config import config
from app.core.constants import DAYS_SHORT
from app.core.enums import Keyboard, UserRole, WeekType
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
    group_callback: Callable[[int], CallbackData],
    last_button: tuple[str, CallbackData] | None = None,
) -> InlineKeyboardMarkup:
    """Строит клавиатуру групп из конфига. Элемент "-" в списке групп превращается в кнопку-разделитель.

    Если передана last_button, она добавляется отдельной строкой в конце.
    """

    builder = InlineKeyboardBuilder()

    for group in config.groups:
        if group == "-":
            builder.button(text=group, callback_data=ChangeCallbackFactory(action="ignore", value=0))
        else:
            builder.button(text=group, callback_data=group_callback(keyboard_data.group_ids[group]))

    builder.adjust(3)

    if last_button is not None:
        rows = [len(row) for row in builder.as_markup().inline_keyboard]
        text, callback_data = last_button
        builder.button(text=text, callback_data=callback_data)
        builder.adjust(*rows, 1)

    return builder.as_markup()


def get_teachers() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру выбора преподавателя."""

    builder = InlineKeyboardBuilder()
    for teacher in sorted(config.teachers):
        builder.button(
            text=teacher,
            callback_data=ChangeCallbackFactory(action="teacher", value=keyboard_data.teacher_ids[teacher]),
        )
    builder.adjust(2)
    return builder.as_markup()


def get_groups() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру выбора группы."""

    return _groups_keyboard(lambda group_id: ChangeCallbackFactory(action="group", value=group_id))


def get_rooms() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру выбора аудитории."""

    builder = InlineKeyboardBuilder()
    for room in config.rooms:
        builder.button(
            text=room,
            callback_data=ChangeCallbackFactory(action="room", value=keyboard_data.room_ids[room]),
        )
    builder.adjust(3)
    return builder.as_markup()


def get_default_teachers() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру выбора преподавателя по умолчанию, включая сотрудников-студентов."""

    builder = InlineKeyboardBuilder()
    for teacher in config.all_personal:
        builder.button(
            text=teacher,
            callback_data=DefaultChangeCallbackFactory(
                action="default_teacher",
                value=keyboard_data.teacher_ids[teacher],
            ),
        )
    builder.button(
        text="Очистить",
        callback_data=DefaultChangeCallbackFactory(action="default_teacher", value=0),
    )
    builder.adjust(2)
    return builder.as_markup()


def get_default_groups() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру выбора группы по умолчанию."""

    return _groups_keyboard(
        lambda group_id: DefaultChangeCallbackFactory(action="default_group", value=group_id),
        last_button=("Очистить", DefaultChangeCallbackFactory(action="default_group", value=0)),
    )


def get_days(keyboard: Keyboard, week: WeekType, day: int, value: int) -> InlineKeyboardMarkup:
    """Возвращает клавиатуру с днями недели и кнопкой смены недели."""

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


def get_sheets(user_role: UserRole) -> InlineKeyboardMarkup:
    """Возвращает клавиатуру выбора типа расписания для скачивания."""

    builder = InlineKeyboardBuilder()
    builder.button(text="Преподаватель", callback_data=ChangeCallbackFactory(action="teacher_sheet", value=0))
    builder.button(text="Группа", callback_data=ChangeCallbackFactory(action="group_sheet", value=0))
    if user_role == UserRole.TEACHER:
        builder.button(text="Кабинет", callback_data=ChangeCallbackFactory(action="room_sheet", value=0))
    builder.adjust(2)
    return builder.as_markup()
