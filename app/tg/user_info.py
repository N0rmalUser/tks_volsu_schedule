from datetime import datetime

from dateutil.relativedelta import relativedelta

from app.core.constants import TZ
from app.core.enums import UserRole
from app.schemas.api import UserOut


ROLE_NAMES = {
    UserRole.STUDENT: "СТУДЕНТЕ",
    UserRole.TEACHER: "ПРЕПОДАВАТЕЛЕ",
    UserRole.ADMIN: "АДМИНИСТРАТОРЕ",
}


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


def user_info(user: UserOut) -> str:
    return f"""
Информация о {ROLE_NAMES.get(user.role, "ПОЛЬЗОВАТЕЛЕ")}:
Дата регистрации:
    <code>{user.created_at.strftime("%Y-%m-%d %H:%M:%S")}</code>
    <code>{format_date(user.created_at)}</code>

<code>Заблокировал: </code> <code>{user.bot_blocked}</code>
<code>Отслеживается:</code> <code>{user.tg_tracking}</code>
<code>Преподаватель:</code> <code>{user.teacher.name if user.teacher else None}</code>
<code>Группа:       </code> <code>{user.group.name if user.group else None}</code>
"""
