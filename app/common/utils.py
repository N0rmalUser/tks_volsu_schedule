from datetime import date, datetime, timedelta

from app.core.constants import TZ
from app.core.enums import WeekType
from app.services import schedule_config


def get_week_type(day: date) -> WeekType:
    """Определяет числитель или знаменатель для даты.

    Недели отсчитываются непрерывно от 1 сентября текущего учебного года,
    поэтому результат не зависит от количества ISO-недель в году.
    """

    def week_start(value: date) -> date:
        return value - timedelta(days=value.weekday())

    year = day.year if day.month >= 9 else day.year - 1
    weeks_passed = (week_start(day) - week_start(date(year, 9, 1))).days // 7
    first_week_is_numerator = schedule_config.current().numerator != 0
    is_numerator = (weeks_passed % 2 == 0) == first_week_is_numerator

    return WeekType.ODD if is_numerator else WeekType.EVEN


def get_today() -> tuple[int, WeekType]:
    """Возвращает сегодняшний день недели (1-6) и тип недели. В воскресенье возвращает следующий понедельник."""

    today = datetime.now(TZ).date()
    if today.isoweekday() == 7:
        today += timedelta(days=1)

    return today.isoweekday(), get_week_type(today)
