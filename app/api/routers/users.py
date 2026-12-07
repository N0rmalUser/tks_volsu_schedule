from typing import Annotated, Literal, Protocol

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import inspect

from app.api.dependencies import SessionDep, require_client
from app.core.enums import Platform, UserRole
from app.database.models import User
from app.database.repository.directory import DirectoryRepository
from app.database.repository.user import UserRepository, UserSort
from app.schemas.api import NOT_NULLABLE_USER_FIELDS, DirectoryItem, UserOut, UserPage, UserPatch
from app.services.user import UserService


router = APIRouter(
    prefix="/users",
    tags=["users"],
    dependencies=[Depends(require_client)],
)
log = structlog.get_logger()

# Поле с id → связь, которую надо перечитать после его изменения.
RELATION_BY_FIELD = {
    "group_id": "group",
    "teacher_id": "teacher",
    "default_group_id": "default_group",
    "default_teacher_id": "default_teacher",
}


class _Named(Protocol):
    id: int
    name: str


def _item(entity: _Named | None) -> DirectoryItem | None:
    return DirectoryItem(id=entity.id, name=entity.name) if entity else None


def _to_out(service: UserService) -> UserOut:
    user = service.user
    return UserOut(
        id=user.id,
        platform=user.platform,
        platform_user_id=user.platform_user_id,
        role=user.role,
        group=_item(user.group),
        teacher=_item(user.teacher),
        default_group=_item(user.default_group),
        default_teacher=_item(user.default_teacher),
        default_id=service.get_default_id(),
        created_at=user.created_at,
        last_seen_at=user.last_seen_at,
        bot_blocked=user.bot_blocked,
        tg_topic_id=user.tg_topic_id,
        tg_tracking=user.tg_tracking,
    )


async def _load_relations(session: SessionDep, user: User, names: list[str] | None = None) -> None:
    """Подгружает связи и поля, которых нет в памяти (например, created_at только что созданного пользователя).

    Явно переданные names перечитываются всегда.
    """

    if names is None:
        unloaded = inspect(user).unloaded
        names = [name for name in (*RELATION_BY_FIELD.values(), "created_at") if name in unloaded]
    if names:
        await session.refresh(user, attribute_names=names)


async def _validate_ids(session: SessionDep, patch: UserPatch) -> None:
    directory = DirectoryRepository(session)
    checks = {
        "group_id": directory.get_group_by_id,
        "default_group_id": directory.get_group_by_id,
        "teacher_id": directory.get_teacher_by_id,
        "default_teacher_id": directory.get_teacher_by_id,
    }

    for field in patch.model_fields_set & checks.keys():
        value = getattr(patch, field)
        if value is not None and await checks[field](value) is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"{field}: записи с id {value} нет",
            )


@router.get("")
async def list_users(  # noqa: PLR0913, PLR0917
    session: SessionDep,
    platform: Platform | None = None,
    role: UserRole | None = None,
    search: Annotated[str | None, Query(max_length=20, description="Часть ID в мессенджере")] = None,
    bot_blocked: bool | None = None,
    sort: Annotated[UserSort, Query(description="По какому полю сортировать")] = "created_at",
    order: Annotated[Literal["asc", "desc"], Query(description="По возрастанию или убыванию")] = "desc",
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> UserPage:
    """Пользователи для админки, по умолчанию новые сверху."""

    users, total = await UserRepository(session).search(
        platform=platform,
        role=role,
        id_contains=search,
        bot_blocked=bot_blocked,
        sort=sort,
        descending=order == "desc",
        limit=limit,
        offset=offset,
    )
    return UserPage(total=total, items=[_to_out(UserService(session, user)) for user in users])


@router.get("/by-tg-topic/{topic_id}")
async def get_user_by_tg_topic(topic_id: int, session: SessionDep) -> UserOut:
    """Пользователь, которому принадлежит топик в админском чате Telegram."""

    service = await UserService.from_tg_topic(session, tg_topic_id=topic_id)
    if service is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Топик не привязан ни к одному пользователю")

    await _load_relations(session, service.user)
    return _to_out(service)


async def _get_existing(session: SessionDep, platform: Platform, platform_user_id: int) -> UserService:
    user = await UserRepository(session).get(platform=platform, platform_user_id=platform_user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден")
    await _load_relations(session, user)
    return UserService(session, user)


@router.get("/{platform}/{platform_user_id}")
async def get_user(platform: Platform, platform_user_id: int, session: SessionDep) -> UserOut:
    """Пользователь без регистрации: если его нет, 404."""

    return _to_out(await _get_existing(session, platform, platform_user_id))


@router.put("/{platform}/{platform_user_id}")
async def ensure_user(platform: Platform, platform_user_id: int, session: SessionDep) -> UserOut:
    """Возвращает пользователя и регистрирует его при первом обращении."""

    service = await UserService.create(session, platform, platform_user_id)
    await _load_relations(session, service.user)
    return _to_out(service)


@router.patch("/{platform}/{platform_user_id}")
async def update_user(
    platform: Platform,
    platform_user_id: int,
    patch: UserPatch,
    session: SessionDep,
) -> UserOut:
    """Меняет переданные поля. Незарегистрированный пользователь создаётся."""

    for field in patch.model_fields_set & NOT_NULLABLE_USER_FIELDS:
        if getattr(patch, field) is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"{field} не может быть null")

    await _validate_ids(session, patch)

    service = await UserService.create(session, platform, platform_user_id)
    user = service.user
    changes = patch.model_dump(exclude_unset=True)
    previous = {field: getattr(user, field) for field in changes}

    await UserRepository(session).update(user=user, **changes)
    await session.flush()

    await _load_relations(session, user, [RELATION_BY_FIELD[f] for f in changes if f in RELATION_BY_FIELD])
    await _load_relations(session, user)

    log.info(
        "user.updated",
        platform=platform,
        platform_user_id=platform_user_id,
        changes=changes,
        previous=previous,
    )
    return _to_out(service)
