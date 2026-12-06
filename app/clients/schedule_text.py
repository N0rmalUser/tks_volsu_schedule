from app.clients.backend import BackendClient, BackendError
from app.common.schedule_formatter import ScheduleFormatter
from app.core.enums import Keyboard, WeekType
from app.schemas.api import DaySchedule


UNAVAILABLE_TEXT = "Сервис расписания временно недоступен, попробуйте через пару минут"
NOT_FOUND_TEXT = {
    Keyboard.STUDENT: "Нет такой группы",
    Keyboard.TEACHER: "Нет такого преподавателя",
    Keyboard.ROOM: "Нет такой аудитории",
}


async def fetch_schedule_text(
    client: BackendClient,
    target: Keyboard,
    value: int,
    *,
    day: int | None = None,
    week: WeekType | None = None,
) -> tuple[str, DaySchedule | None]:
    """Возвращает текст расписания для ботов и само расписание (None, если объекта нет).

    Без day и week бэкенд берёт сегодняшний день.
    """

    try:
        if target == Keyboard.TEACHER:
            schedule = await client.teacher_schedule(value, day_of_week=day, week_type=week)
        elif target == Keyboard.ROOM:
            schedule = await client.room_schedule(value, day_of_week=day, week_type=week)
        else:
            schedule = await client.group_schedule(value, day_of_week=day, week_type=week)
    except BackendError as e:
        if e.status == 404:
            return NOT_FOUND_TEXT[target], None
        raise

    return ScheduleFormatter.from_api(target, schedule), schedule
