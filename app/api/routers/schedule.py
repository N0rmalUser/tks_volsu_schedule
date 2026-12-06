from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.dependencies import DayDep, DayQuery, ScheduleServiceDep, SessionDep, require_client
from app.common.utils import get_today
from app.core.enums import WeekType
from app.database.repository.directory import DirectoryRepository
from app.schemas.api import DaySchedule, DirectoryItem, Lesson, TeacherDaySchedule, TeacherLesson


router = APIRouter(prefix="/schedule", tags=["schedule"], dependencies=[Depends(require_client)])
log = structlog.get_logger()

SATURDAY = 6


def _day_kind(day: DayQuery) -> str:
    """Сегодня, завтра или другой день — для графика «на какой день смотрят»."""

    today, week = get_today()
    if (day.day_of_week, day.week_type) == (today, week):
        return "today"
    other_week = WeekType.EVEN if week == WeekType.ODD else WeekType.ODD
    tomorrow = (today + 1, week) if today < SATURDAY else (1, other_week)
    return "tomorrow" if (day.day_of_week, day.week_type) == tomorrow else "other"


def _log_request(target: str, name: str, day: DayQuery) -> None:
    log.info("schedule.requested", target=target, name=name, day=_day_kind(day))


def _not_found(what: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{what} не найден(а)")


@router.get("/groups/{group_id}")
async def get_group_schedule(
    group_id: int,
    day: DayDep,
    session: SessionDep,
    service: ScheduleServiceDep,
    subgroup: Annotated[int | None, Query(ge=1, description="Без подгруппы — пары всех подгрупп")] = None,
) -> DaySchedule:
    # TODO: ScheduleService сам открывает сессии и сообщает об отсутствии группы строкой вместо имени.
    #  Когда сервис начнёт принимать сессию и возвращать None, эта проверка станет не нужна.
    group = await DirectoryRepository(session).get_group_by_id(group_id)
    if group is None:
        raise _not_found("Группа")

    _, entries = await service.get_group_schedule(
        group_id=group_id,
        day_of_week=day.day_of_week,
        week=day.week_type,
        subgroup=subgroup,
    )

    _log_request("group", group.name, day)
    return DaySchedule(
        target=DirectoryItem(id=group.id, name=group.name),
        day_of_week=day.day_of_week,
        week_type=day.week_type,
        lessons=[Lesson.from_entry(entry) for entry in entries],
    )


@router.get("/teachers/{teacher_id}")
async def get_teacher_schedule(
    teacher_id: int,
    day: DayDep,
    session: SessionDep,
    service: ScheduleServiceDep,
) -> TeacherDaySchedule:
    """Пары преподавателя с учётом замен, а для сотрудников-студентов — ещё и пары их группы."""

    teacher = await DirectoryRepository(session).get_teacher_by_id(teacher_id)
    if teacher is None:
        raise _not_found("Преподаватель")

    _, entries = await service.get_teacher_full_schedule(
        teacher_id=teacher_id,
        day_of_week=day.day_of_week,
        week=day.week_type,
    )

    _log_request("teacher", teacher.name, day)
    return TeacherDaySchedule(
        target=DirectoryItem(id=teacher.id, name=teacher.name),
        day_of_week=day.day_of_week,
        week_type=day.week_type,
        lessons=[TeacherLesson.from_entry(entry, is_own=is_own) for entry, is_own in entries],
    )


@router.get("/rooms/{room_id}")
async def get_room_schedule(
    room_id: int,
    day: DayDep,
    session: SessionDep,
    service: ScheduleServiceDep,
) -> DaySchedule:
    """Для составной аудитории (PARENT_ROOMS) возвращает пары всех её частей, в поле room — конкретная часть."""

    room = await DirectoryRepository(session).get_room_by_id(room_id)
    if room is None:
        raise _not_found("Аудитория")

    _, entries = await service.get_room_schedule(
        room_id=room_id,
        day_of_week=day.day_of_week,
        week=day.week_type,
    )

    _log_request("room", room.name, day)
    return DaySchedule(
        target=DirectoryItem(id=room.id, name=room.name),
        day_of_week=day.day_of_week,
        week_type=day.week_type,
        lessons=[Lesson.from_entry(entry) for entry in entries],
    )
