import asyncio
import contextlib
import re
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

import structlog
from sqlalchemy import bindparam, delete, func, insert, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.core import config
from app.core.constants import TZ
from app.core.enums import Platform
from app.core.log_buffer import TELEMETRY_LOGGER, get_buffer
from app.database.models import DailyMetric, Heartbeat, LogRecord, User
from app.database.session import session_scope
from app.schemas.telemetry import SERVICES, ImportStatus, LogIn, LogOut, ServiceStatus, StatusOut


log = structlog.get_logger(TELEMETRY_LOGGER)

WRITE_INTERVAL = 2
HEARTBEAT_INTERVAL = 30
MAINTENANCE_INTERVAL = 3600
BATCH_SIZE = 1000
HEARTBEAT_DAYS = 7
# Сервис считается живым, если пульс был не раньше, чем столько секунд назад.
ALIVE_SECONDS = 90

STARTED_EVENTS = ("bot_started", "worker.started", "backend.started")
EXCEPTION_LINE = re.compile(r"^[\w.]+(Error|Exception|Exit|Interrupt|Warning)\b")

# Точное время последнего пульса. В базе — только минуты, этого хватает для истории.
_last_seen: dict[str, datetime] = {}


def now() -> datetime:
    return datetime.now(UTC)


async def write_logs(rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    async with session_scope() as session:
        await session.execute(insert(LogRecord), rows)


# Что считается использованием бота: сообщение или нажатие кнопки (как в графике запросов).
USER_ACTIVITY_KINDS = ("message", "callback")

_users = User.__table__
_TOUCH_USER = (
    update(_users)
    .where(_users.c.platform == bindparam("b_platform"), _users.c.platform_user_id == bindparam("b_user_id"))
    .values(last_seen_at=func.greatest(func.coalesce(_users.c.last_seen_at, bindparam("b_ts")), bindparam("b_ts")))
)


async def touch_users(records: list[LogIn]) -> None:
    """Обновляет users.last_seen_at по сообщениям и нажатиям кнопок из пачки логов бота.

    Время не откатывается назад, если пачки пришли не по порядку. Сбой не мешает принять логи:
    иначе бот прислал бы ту же пачку ещё раз и записи задвоились бы.
    """

    latest: dict[tuple[Platform, int], datetime] = {}
    for record in records:
        if record.event != "bot.update" or record.data.get("kind") not in USER_ACTIVITY_KINDS:
            continue
        if record.user_id is None or record.platform not in Platform:
            continue
        key = (Platform(record.platform), record.user_id)
        if key not in latest or record.ts > latest[key]:
            latest[key] = record.ts
    if not latest:
        return

    params = [{"b_platform": platform, "b_user_id": user_id, "b_ts": ts} for (platform, user_id), ts in latest.items()]
    try:
        async with session_scope() as session:
            await session.execute(_TOUCH_USER, params)
    except Exception as error:
        log.warning("telemetry.touch_users_failed", error=str(error), users=len(params))


async def record_heartbeat(service: str) -> None:
    moment = now()
    _last_seen[service] = moment
    minute = moment.replace(second=0, microsecond=0)
    async with session_scope() as session:
        await session.execute(pg_insert(Heartbeat).values(service=service, minute=minute).on_conflict_do_nothing())


async def _write_loop() -> None:
    """Пишет логи самого бэкенда и его пульс. Сбой базы не роняет бэкенд: записи ждут следующей попытки."""

    pending: list[dict[str, Any]] = []
    failing = False
    next_heartbeat = 0.0
    loop = asyncio.get_running_loop()
    while True:
        try:
            if loop.time() >= next_heartbeat:
                await record_heartbeat("backend")
                next_heartbeat = loop.time() + HEARTBEAT_INTERVAL
            buffer = get_buffer()
            while buffer is not None:
                pending = pending or buffer.take(BATCH_SIZE)
                if not pending:
                    break
                await write_logs(pending)
                pending = []
            if failing:
                failing = False
                log.info("telemetry.write_recovered")
        except Exception as error:
            if not failing:
                failing = True
                log.warning("telemetry.write_failed", error=str(error))
        await asyncio.sleep(WRITE_INTERVAL)


def _day_bounds(day: date) -> tuple[datetime, datetime]:
    start = datetime.combine(day, time.min, TZ)
    return start, start + timedelta(days=1)


ROLLUP_SQL = text("""
    SELECT 'requests' AS metric, platform AS key, count(*) AS value
    FROM logs WHERE event = 'bot.update' AND data->>'kind' IN ('message', 'callback')
        AND ts >= :start AND ts < :end AND platform IS NOT NULL
    GROUP BY platform
    UNION ALL
    SELECT 'users', coalesce(platform, 'all'), count(DISTINCT platform || ':' || user_id)
    FROM logs WHERE event = 'bot.update' AND data->>'kind' IN ('message', 'callback')
        AND ts >= :start AND ts < :end AND platform IS NOT NULL
    GROUP BY GROUPING SETS ((platform), ())
    UNION ALL
    SELECT 'errors', service, count(*)
    FROM logs WHERE level IN ('error', 'critical') AND ts >= :start AND ts < :end
    GROUP BY service
    UNION ALL
    SELECT 'blocked', 'all', count(*)
    FROM logs WHERE event = 'user.bot_blocked' AND ts >= :start AND ts < :end
""")


async def rollup_day(day: date) -> None:
    start, end = _day_bounds(day)
    async with session_scope() as session:
        rows = (await session.execute(ROLLUP_SQL, {"start": start, "end": end})).all()
        await session.execute(delete(DailyMetric).where(DailyMetric.day == day))
        values = [{"day": day, "metric": m, "key": k, "value": v} for m, k, v in rows if v]
        if values:
            await session.execute(insert(DailyMetric), values)


async def maintenance(days: int) -> None:
    """Пересчитывает итоги последних days дней и удаляет устаревшие логи и пульс."""

    today = datetime.now(TZ).date()
    for offset in range(days):
        await rollup_day(today - timedelta(days=offset))

    retention = timedelta(days=config.admin.log_retention_days)
    async with session_scope() as session:
        removed = await session.execute(delete(LogRecord).where(LogRecord.ts < now() - retention))
        await session.execute(delete(Heartbeat).where(Heartbeat.minute < now() - timedelta(days=HEARTBEAT_DAYS)))
    if removed.rowcount:
        log.info("telemetry.logs_removed", rows=removed.rowcount)


async def _maintenance_loop() -> None:
    # При запуске — все дни, что ещё хранятся (вдруг бэкенд долго лежал), дальше раз в час — вчера и сегодня.
    days = config.admin.log_retention_days + 1
    while True:
        try:
            await maintenance(days)
        except Exception:
            log.exception("telemetry.maintenance_failed")
        days = 2
        await asyncio.sleep(MAINTENANCE_INTERVAL)


class Telemetry:
    """Фоновые задачи бэкенда. start() — при запуске, stop() — при остановке."""

    def __init__(self) -> None:
        self.tasks: list[asyncio.Task[None]] = []

    def start(self) -> None:
        self.tasks = [
            asyncio.create_task(_write_loop(), name="telemetry-write"),
            asyncio.create_task(_maintenance_loop(), name="telemetry-maintenance"),
        ]

    async def stop(self) -> None:
        for task in self.tasks:
            task.cancel()
        for task in self.tasks:
            with contextlib.suppress(asyncio.CancelledError):
                await task
        buffer = get_buffer()
        if buffer is not None:
            with contextlib.suppress(Exception):
                await write_logs(buffer.take(BATCH_SIZE * 5))


def to_out(record: LogRecord) -> LogOut:
    return LogOut.model_validate(record, from_attributes=True)


def _error_text(record: LogRecord | None) -> str | None:
    if record is None:
        return None
    data = record.data
    text_ = str(data.get("detail") or data.get("exception") or data.get("error") or record.event)
    # Из трейсбека нужна строка с самим исключением, а не служебные приписки после неё.
    lines = [line.strip() for line in text_.strip().splitlines() if line.strip()]
    exception_lines = [line for line in lines if EXCEPTION_LINE.match(line)]
    return (exception_lines or lines or [""])[-1][:300]


async def _last_event(session: Any, *events: str) -> LogRecord | None:
    stmt = select(LogRecord).where(LogRecord.event.in_(events)).order_by(LogRecord.ts.desc()).limit(1)
    return await session.scalar(stmt)


def _is_recent(last_seen: datetime | None, moment: datetime) -> bool:
    return last_seen is not None and (moment - last_seen).total_seconds() < ALIVE_SECONDS


async def get_status() -> StatusOut:
    moment = now()
    hour_start = moment.replace(minute=0, second=0, microsecond=0)
    origin = hour_start - timedelta(hours=23)

    async with session_scope() as session:
        minutes = await session.execute(
            select(Heartbeat.service, func.date_bin(timedelta(hours=1), Heartbeat.minute, origin), func.count())
            .where(Heartbeat.minute >= origin)
            # По номерам столбцов: одинаковые выражения с разными параметрами Postgres считает разными.
            .group_by(text("1"), text("2"))
        )
        last_minutes = dict(
            (
                await session.execute(select(Heartbeat.service, func.max(Heartbeat.minute)).group_by(Heartbeat.service))
            ).all()
        )
        first_minutes = dict(
            (
                await session.execute(select(Heartbeat.service, func.min(Heartbeat.minute)).group_by(Heartbeat.service))
            ).all()
        )
        starts = await session.execute(
            select(
                LogRecord.service,
                func.max(LogRecord.ts),
                func.count().filter(LogRecord.ts >= moment - timedelta(days=7)),
            )
            .where(LogRecord.event.in_(STARTED_EVENTS))
            .group_by(LogRecord.service)
        )
        started = {service: (last, count) for service, last, count in starts.all()}

        imports = []
        for kind, ok_event, fail_events in (
            ("college", "schedule.college_updated", ("schedule.automatic_update_failed",)),
            ("university", "schedule.university_updated", ()),
        ):
            ok = await _last_event(session, ok_event)
            failed_stmt = (
                select(LogRecord)
                .where(
                    (LogRecord.event.in_(fail_events))
                    | ((LogRecord.event == "schedule.import_failed") & (LogRecord.data["group_type"].astext == kind))
                )
                .order_by(LogRecord.ts.desc())
                .limit(1)
            )
            failed = await session.scalar(failed_stmt)
            imports.append(
                ImportStatus(
                    kind=kind,
                    last_ok=ok.ts if ok else None,
                    rows=ok.data.get("rows") if ok else None,
                    last_error_at=failed.ts if failed else None,
                    last_error=_error_text(failed),
                )
            )

    per_hour: dict[str, dict[int, int]] = {}
    for service, bucket, count in minutes.all():
        per_hour.setdefault(service, {})[int((bucket - origin).total_seconds() // 3600)] = count

    services = []
    for service in SERVICES:
        last_seen = _last_seen.get(service) or last_minutes.get(service)
        first = first_minutes.get(service)
        uptime: list[float | None] = []
        for index in range(24):
            hour = origin + timedelta(hours=index)
            if first is None or hour + timedelta(hours=1) <= first.replace(minute=0):
                uptime.append(None)
                continue
            # Текущий час ещё идёт, а в первый час данных сервис мог появиться не с начала часа.
            span_start = max(hour, first)
            span_end = min(hour + timedelta(hours=1), moment)
            span = max(1, round((span_end - span_start).total_seconds() / 60))
            uptime.append(min(1.0, per_hour.get(service, {}).get(index, 0) / span))
        last_start, restarts = started.get(service, (None, 0))
        services.append(
            ServiceStatus(
                service=service,
                alive=service == "backend" or _is_recent(last_seen, moment),
                last_seen=moment if service == "backend" else last_seen,
                started_at=last_start,
                restarts_7d=restarts,
                uptime=uptime,
            )
        )

    return StatusOut(now=moment, services=services, imports=imports)
