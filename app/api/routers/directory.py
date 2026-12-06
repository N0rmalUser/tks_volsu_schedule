from datetime import datetime, timedelta

from fastapi import APIRouter, Depends

from app.api.dependencies import ScheduleServiceDep, require_client
from app.common.utils import get_week_type
from app.core.constants import TZ
from app.schemas.api import Directory, DirectoryItem, TeacherItem, Today
from app.schemas.settings import GROUP_SEPARATOR
from app.services import schedule_config


router = APIRouter(tags=["directory"], dependencies=[Depends(require_client)])


def _items(names: list[str], ids: dict[str, int]) -> list[DirectoryItem]:
    """Сохраняет порядок из справочников и пропускает то, чего ещё нет в базе."""

    return [DirectoryItem(id=ids[name], name=name) for name in names if name in ids]


@router.get("/directory")
async def get_directory(service: ScheduleServiceDep) -> Directory:
    directories = schedule_config.current()
    groups = [group for group in directories.groups if group != GROUP_SEPARATOR]
    group_ids = await service.get_group_ids(groups)
    teacher_ids = await service.get_teacher_ids(directories.all_personal)

    return Directory(
        groups=_items(groups, group_ids),
        group_layout=[
            group_ids[name] if name != GROUP_SEPARATOR else None
            for name in directories.groups
            if name == GROUP_SEPARATOR or name in group_ids
        ],
        teachers=[
            TeacherItem(id=teacher_ids[name], name=name, is_teacher=name in directories.teachers)
            for name in directories.all_personal
            if name in teacher_ids
        ],
        rooms=_items(directories.rooms, await service.get_room_ids(directories.rooms)),
    )


@router.get("/calendar/today")
async def get_today_info() -> Today:
    today = datetime.now(TZ).date()
    if today.isoweekday() == 7:
        today += timedelta(days=1)

    return Today(date=today, day_of_week=today.isoweekday(), week_type=get_week_type(today))
