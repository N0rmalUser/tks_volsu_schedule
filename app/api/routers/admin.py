import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import FileResponse

from app.api import uploads
from app.api.dependencies import SessionDep, require_client
from app.common.schedule_update import update_college_schedule, update_university_schedule
from app.core import config
from app.core.constants import GROUPS_SCHEDULE_PATH
from app.core.enums import GroupType, UserRole
from app.database.models import User
from app.database.repository.schedule import ScheduleRepository
from app.database.repository.user import UserRepository
from app.schemas.api import ImportResult, PanelLinks, Stats, UniversityFile, UploadedFile
from app.schemas.settings import ScheduleConfig
from app.services import schedule_config
from app.services.schedule import ScheduleService


router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_client)],
)
log = structlog.get_logger()

# Импорты по очереди: каждый удаляет и заново вставляет пары. Блокировки в процессе хватает, пока бэкенд один.
_import_lock = asyncio.Lock()


async def _run_import(group_type: GroupType, update: Callable[[], Awaitable[int]]) -> ImportResult:
    async with _import_lock:
        try:
            rows = await update()
        except Exception as error:
            log.exception("schedule.import_failed", group_type=group_type)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Импорт не удался: {error}",
            ) from None
    return ImportResult(group_type=group_type, rows=rows)


@router.post("/imports/college")
async def import_college() -> ImportResult:
    """Перезаливает расписание колледжа из API ВолГУ."""

    return await _run_import(GroupType.COLLEGE, update_college_schedule)


@router.post("/imports/university")
async def import_university() -> ImportResult:
    """Перезаливает расписание университета из загруженных docx-файлов."""

    return await _run_import(GroupType.UNIVERSITY, update_university_schedule)


@router.get("/university/files")
async def list_university_files() -> list[UniversityFile]:
    """Загруженные docx с расписанием групп университета."""

    if not GROUPS_SCHEDULE_PATH.exists():
        return []
    files = []
    for path in sorted(GROUPS_SCHEDULE_PATH.glob("*.docx"), key=lambda item: item.name.lower()):
        stat = path.stat()
        files.append(
            UniversityFile(name=path.name, size=stat.st_size, modified=datetime.fromtimestamp(stat.st_mtime, tz=UTC))
        )
    return files


@router.get("/university/files/{filename}")
async def download_university_file(filename: str) -> FileResponse:
    """Отдаёт загруженный docx как вложение."""

    uploads.check_name(filename)
    path = GROUPS_SCHEDULE_PATH / filename
    if not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Файла нет")
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=filename,
    )


@router.delete("/university/files/{filename}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_university_file(filename: str) -> None:
    """Удаляет docx. Пары из него пропадут из базы после следующего импорта университета."""

    uploads.check_name(filename)
    path = GROUPS_SCHEDULE_PATH / filename
    if not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Файла нет")
    path.unlink()
    log.info("schedule.file_deleted", file=filename)


@router.put("/university/files/{filename}")
async def upload_university_file(filename: str, request: Request) -> UploadedFile:
    """Сохраняет docx с расписанием группы (тело запроса — содержимое файла). Файл с тем же именем заменяется.

    Чтобы новое расписание попало в базу, после загрузки файлов вызовите импорт университета.
    """

    uploads.check_name(filename)
    content = await uploads.read_body(request)
    await uploads.check_docx(content)
    uploads.save_atomic(GROUPS_SCHEDULE_PATH / filename, content)

    log.info("schedule.file_uploaded", file=filename, size=len(content))
    return UploadedFile(name=filename, size=len(content))


@router.get("/settings/schedule")
async def get_schedule_config() -> ScheduleConfig:
    """Справочники расписания: группы, преподаватели, аудитории, замены."""

    return schedule_config.current()


@router.put("/settings/schedule")
async def update_schedule_config(new_config: ScheduleConfig) -> ScheduleConfig:
    """Сохраняет справочники и добавляет в базу новые группы, преподавателей и аудитории.

    Боты увидят изменения, когда обновят кэш справочника (до 5 минут). Алиасы и замены колледжа применяются
    при следующем импорте расписания.
    """

    async with _import_lock:
        await schedule_config.save(new_config)
        await ScheduleService().init_schedule()

    log.info("schedule_config.updated")
    return new_config


@router.get("/stats")
async def get_stats(session: SessionDep) -> Stats:
    users = UserRepository(session)
    return Stats(
        users_by_platform=await users.count_by(User.platform),
        users_by_role=await users.count_by(User.role),
        teachers_by_platform=await users.count_by(User.platform, User.role == UserRole.TEACHER),
        users_blocked=await users.count_blocked(),
        lessons_by_type=await ScheduleRepository(session).count_by_group_type(),
    )


@router.get("/links")
async def get_links() -> PanelLinks:
    """Шаблоны ссылок на переписку с пользователем: топик в админском чате Telegram и диалог сообщества VK."""

    telegram_topic = vk_dialog = None
    chat_id = config.admin.admin_chat_id
    if chat_id is not None:
        # У супергрупп id вида -100XXXXXXXXXX, а в ссылках t.me/c/ используется XXXXXXXXXX.
        internal_id = str(chat_id).removeprefix("-100").removeprefix("-")
        telegram_topic = f"https://t.me/c/{internal_id}/{{topic_id}}"
    if config.admin.vk_group_id is not None:
        vk_dialog = f"https://vk.ru/gim{config.admin.vk_group_id}/convo/{{user_id}}?entrypoint=list_all"
    return PanelLinks(telegram_topic=telegram_topic, vk_dialog=vk_dialog)
