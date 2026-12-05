from datetime import date, datetime, timedelta

from dateutil.relativedelta import relativedelta

from app.common.schedule_formatter import ScheduleFormatter
from app.core.config import config
from app.core.constants import TZ
from app.core.enums import Keyboard, UserRole, WeekType
from app.schemas.keyboard import KeyboardData
from app.schemas.user import UserInfo
from app.services.schedule import ScheduleService
from app.services.user import UserService


keyboard_data = KeyboardData()


def get_week_type(day: date) -> WeekType:
    """Определяет числитель или знаменатель для даты.

    Недели отсчитываются непрерывно от 1 сентября текущего учебного года,
    поэтому результат не зависит от количества ISO-недель в году.
    """

    def week_start(value: date) -> date:
        return value - timedelta(days=value.weekday())

    year = day.year if day.month >= 9 else day.year - 1
    weeks_passed = (week_start(day) - week_start(date(year, 9, 1))).days // 7
    first_week_is_numerator = config.numerator != 0
    is_numerator = (weeks_passed % 2 == 0) == first_week_is_numerator

    return WeekType.ODD if is_numerator else WeekType.EVEN


def get_today() -> tuple[int, WeekType]:
    """Возвращает сегодняшний день недели (1-6) и тип недели. В воскресенье возвращает следующий понедельник."""

    today = datetime.now(TZ).date()
    if today.isoweekday() == 7:
        today += timedelta(days=1)

    return today.isoweekday(), get_week_type(today)


async def get_schedule(target: Keyboard, day: int, week: WeekType, value: int) -> str:
    service = ScheduleService()

    if target == Keyboard.TEACHER:
        teacher_lessons = await service.get_teacher_full_schedule(teacher_id=value, day_of_week=day, week=week)
        return ScheduleFormatter.teacher(day_of_week=day, week_type=week, entries=teacher_lessons)

    if target == Keyboard.STUDENT:
        lessons = await service.get_group_schedule(group_id=value, day_of_week=day, week=week)
        return ScheduleFormatter.group(day_of_week=day, week_type=week, entries=lessons)

    if target == Keyboard.ROOM:
        lessons = await service.get_room_schedule(room_id=value, day_of_week=day, week=week)
        return ScheduleFormatter.room(day_of_week=day, week_type=week, entries=lessons)

    return "Ошибка. Напишите админу /admin"


def _years_word(years: int) -> str:
    if years % 10 == 1 and years % 100 != 11:
        return "год"
    if 2 <= years % 10 <= 4 and not 12 <= years % 100 <= 14:
        return "года"
    return "лет"


def format_date(date_and_time: datetime) -> str:
    """Возвращает время, прошедшее с указанного момента, в виде 'X лет, Y мес., Z дн.'"""

    if date_and_time.tzinfo is None:
        date_and_time = date_and_time.replace(tzinfo=TZ)
    rd = relativedelta(datetime.now(TZ), date_and_time)
    parts = [
        (rd.years, _years_word(rd.years)),
        (rd.months, "мес."),
        (rd.days, "дн."),
        (rd.hours, "ч"),
        (rd.minutes, "мин"),
        (rd.seconds, "сек"),
    ]
    result = [f"{value} {name}" for value, name in parts if value]
    return ", ".join(result) if result else "Только что"


ROLE_NAMES = {
    UserRole.STUDENT: "СТУДЕНТЕ",
    UserRole.TEACHER: "ПРЕПОДАВАТЕЛЕ",
    UserRole.ADMIN: "АДМИНИСТРАТОРЕ",
}


def user_info(service: UserService) -> str:
    """Возвращает информацию о пользователе, подготовленную к отправке админу"""

    info: UserInfo = service.get_user_info()

    return f"""
Информация о {ROLE_NAMES.get(info.role, "ПОЛЬЗОВАТЕЛЕ")}:
Дата регистрации:
    <code>{info.registered.strftime("%Y-%m-%d %H:%M:%S")}</code>
    <code>{format_date(info.registered)}</code>

<code>Заблокировал: </code> <code>{info.blocked}</code>
<code>Отслеживается:</code> <code>{info.tracking}</code>
<code>Преподаватель:</code> <code>{info.teacher_name}</code>
<code>Группа:       </code> <code>{info.group_name}</code>
"""


async def init_keyboard_data() -> None:
    service = ScheduleService()

    sorted_groups = sorted(group for group in config.groups if group != "-")

    keyboard_data.teacher_ids = await service.get_teacher_ids(config.all_personal)
    keyboard_data.group_ids = await service.get_group_ids(sorted_groups)
    keyboard_data.room_ids = await service.get_room_ids(config.rooms)
