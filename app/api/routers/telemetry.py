from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import Text, cast, func, select

from app.api.dependencies import SessionDep, require_client
from app.database.models import LogRecord
from app.schemas.telemetry import (
    HeartbeatIn,
    LogBatch,
    LogPage,
    MetricsOut,
    MetricsRange,
    StatusOut,
    TelemetryAck,
)
from app.services import metrics, telemetry


router = APIRouter(tags=["telemetry"], dependencies=[Depends(require_client)])

LEVELS = {
    "info": ("info", "warning", "error", "critical"),
    "warning": ("warning", "error", "critical"),
    "error": ("error", "critical"),
}


@router.post("/telemetry/logs")
async def receive_logs(batch: LogBatch) -> TelemetryAck:
    """Пачка записей логов бота или воркера."""

    await telemetry.write_logs([record.model_dump() | {"service": batch.service} for record in batch.records])
    await telemetry.touch_users(batch.records)
    return TelemetryAck(accepted=len(batch.records))


@router.post("/telemetry/heartbeat")
async def receive_heartbeat(heartbeat: HeartbeatIn) -> TelemetryAck:
    """Сервис жив. Боты и воркер присылают пульс раз в 30 секунд."""

    await telemetry.record_heartbeat(heartbeat.service)
    return TelemetryAck(accepted=1)


@router.get("/admin/status")
async def get_status() -> StatusOut:
    """Живы ли боты, воркер и бэкенд, доступность по часам за сутки, последние импорты расписания."""

    return await telemetry.get_status()


@router.get("/admin/metrics")
async def get_metrics(session: SessionDep, range_: Annotated[MetricsRange, Query(alias="range")] = "7d") -> MetricsOut:
    return await metrics.get_metrics(session, range_)


@router.get("/admin/logs")
async def list_logs(  # noqa: PLR0913, PLR0917
    session: SessionDep,
    service: str | None = None,
    level: Annotated[str | None, Query(description="Не ниже: info, warning, error")] = None,
    event: str | None = None,
    exclude_event: Annotated[list[str] | None, Query()] = None,
    platform: str | None = None,
    user_id: int | None = None,
    q: Annotated[str | None, Query(max_length=200, description="Текст в событии или полях записи")] = None,
    before_id: Annotated[int | None, Query(description="Записи старше этой — следующая страница")] = None,
    after_id: Annotated[int | None, Query(description="Записи новее этой — для обновления в реальном времени")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> LogPage:
    stmt = select(LogRecord)
    if service:
        stmt = stmt.where(LogRecord.service == service)
    if level in LEVELS:
        stmt = stmt.where(LogRecord.level.in_(LEVELS[level]))
    if event:
        stmt = stmt.where(LogRecord.event == event)
    if exclude_event:
        stmt = stmt.where(LogRecord.event.not_in(exclude_event))
    if platform:
        stmt = stmt.where(LogRecord.platform == platform)
    if user_id is not None:
        stmt = stmt.where(LogRecord.user_id == user_id)
    if q:
        escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        stmt = stmt.where(
            LogRecord.event.ilike(pattern, escape="\\") | cast(LogRecord.data, Text).ilike(pattern, escape="\\")
        )
    if before_id is not None:
        stmt = stmt.where(LogRecord.id < before_id)
    if after_id is not None:
        stmt = stmt.where(LogRecord.id > after_id)

    records = (await session.execute(stmt.order_by(LogRecord.id.desc()).limit(limit + 1))).scalars().all()
    return LogPage(items=[telemetry.to_out(record) for record in records[:limit]], has_more=len(records) > limit)


@router.get("/admin/logs/events")
async def list_events(session: SessionDep) -> dict[str, int]:
    """События за последнюю неделю и сколько раз они случались — для фильтра в журнале."""

    rows = await session.execute(
        select(LogRecord.event, func.count())
        .where(LogRecord.ts >= func.now() - timedelta(days=7))
        .group_by(LogRecord.event)
        .order_by(func.count().desc())
    )
    return dict(rows.all())
