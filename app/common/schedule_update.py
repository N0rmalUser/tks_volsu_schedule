import asyncio

import structlog

from app.common.api_schedule_parser import parse_api_schedule
from app.common.docx_schedule_parser import parse_university_schedule
from app.core.enums import GroupType
from app.services.schedule import ScheduleService


log = structlog.get_logger()


async def update_college_schedule() -> int:
    """Перезаливает расписание колледжа из API. Возвращает число загруженных пар."""

    college_rows = await parse_api_schedule()

    await ScheduleService().import_schedule(
        rows=college_rows,
        group_type=GroupType.COLLEGE,
    )

    log.info("schedule.college_updated", rows=len(college_rows))
    return len(college_rows)


async def update_university_schedule() -> int:
    """Перезаливает расписание университета из docx-файлов. Возвращает число загруженных пар."""

    # python-docx синхронный: разбор в отдельном потоке, чтобы не блокировать event loop.
    university_rows = await asyncio.to_thread(parse_university_schedule)

    await ScheduleService().import_schedule(
        rows=university_rows,
        group_type=GroupType.UNIVERSITY,
    )

    log.info("schedule.university_updated", rows=len(university_rows))
    return len(university_rows)
