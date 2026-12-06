from app.clients.backend import create_backend_client
from app.clients.schedule_text import fetch_schedule_text
from app.core.enums import Keyboard, WeekType
from app.schemas.api import DaySchedule


backend = create_backend_client("telegram")


async def fetch_schedule(
    target: Keyboard,
    value: int,
    *,
    day: int | None = None,
    week: WeekType | None = None,
) -> tuple[str, DaySchedule | None]:
    """Текст расписания и само расписание (None, если объекта нет). Без day и week — сегодняшний день."""

    return await fetch_schedule_text(backend, target, value, day=day, week=week)
