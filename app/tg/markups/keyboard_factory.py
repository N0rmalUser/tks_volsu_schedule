from aiogram.filters.callback_data import CallbackData

from app.core.enums import Keyboard, WeekType


class ChangeCallbackFactory(CallbackData, prefix="start"):
    action: str | None
    value: int


class DayCallbackFactory(CallbackData, prefix="common"):
    action: str | None = None
    value: int
    day: int | None = None
    week: WeekType | None = None
    keyboard: Keyboard | None = None


class DefaultChangeCallbackFactory(CallbackData, prefix="default"):
    action: str | None = None
    value: int
