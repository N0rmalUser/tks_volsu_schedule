from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import config
from app.core.constants import TZ
from app.database.models import DailyMetric, LogRecord
from app.schemas.telemetry import SERVICES, LogOut, MetricsOut, MetricsRange, TopItem, Totals
from app.services.telemetry import to_out


PLATFORMS = ("telegram", "vk")
REQUEST = "event = 'bot.update' AND data->>'kind' IN ('message', 'callback') AND platform IS NOT NULL"
KEYS = (*PLATFORMS, "all")
ISSUES = {
    "callback.retry_after": "retry_after",
    "callback.network_error": "network_error",
    "backend.unavailable": "backend_unavailable",
    "schedule.import_failed": "import_failed",
    "schedule.automatic_update_failed": "import_failed",
}
TOP_SIZE = 10


@dataclass(frozen=True)
class _Range:
    step: timedelta
    count: int
    bucket: str


RANGES: dict[str, _Range] = {
    "24h": _Range(timedelta(hours=1), 24, "hour"),
    "7d": _Range(timedelta(hours=6), 28, "6h"),
    "30d": _Range(timedelta(days=1), 30, "day"),
    "365d": _Range(timedelta(weeks=1), 53, "week"),
}


def _window(spec: _Range, moment: datetime) -> tuple[datetime, datetime]:
    """Начало и конец периода по местному времени: интервалы начинаются ровно с часа, суток или понедельника."""

    local = moment.astimezone(TZ)
    if spec.bucket == "hour":
        end = local.replace(minute=0, second=0, microsecond=0) + spec.step
    elif spec.bucket == "6h":
        end = local.replace(hour=local.hour - local.hour % 6, minute=0, second=0, microsecond=0) + spec.step
    else:
        midnight = local.replace(hour=0, minute=0, second=0, microsecond=0)
        end = midnight + timedelta(days=1)
        if spec.bucket == "week":
            end = midnight - timedelta(days=local.weekday()) + spec.step
    return end - spec.step * spec.count, end


class _Buckets:
    def __init__(self, start: datetime, step: timedelta, count: int) -> None:
        self.start, self.step, self.count = start, step, count

    def index(self, moment: datetime) -> int | None:
        index = int((moment - self.start) / self.step)
        return index if 0 <= index < self.count else None

    def zeros(self) -> list[int]:
        return [0] * self.count

    def series(self, rows: Any, keys: tuple[str, ...]) -> dict[str, list[int]]:
        """rows: (интервал, ключ, значение) → {ключ: значения по интервалам}."""

        result = {key: self.zeros() for key in keys}
        for bucket, key, value in rows:
            index = self.index(bucket)
            if index is not None and key in result:
                result[key][index] += int(value)
        return result


async def _rows(session: AsyncSession, sql: str, **params: Any) -> list[Any]:
    return list((await session.execute(text(sql), params)).all())


@dataclass
class _Series:
    requests: dict[str, list[int]]
    users: dict[str, list[int]]
    errors: dict[str, list[int]]
    blocked: list[int]
    totals_users: dict[str, int]
    latency_p50: list[float | None]
    latency_p95: list[float | None]
    server_errors: list[int]


async def _rollup_series(session: AsyncSession, buckets: _Buckets, start: datetime, end: datetime) -> _Series:
    """За год: итоги дней, сложенные по неделям. Пользователи — средний дневной охват недели."""

    stmt = select(DailyMetric).where(
        DailyMetric.day >= start.astimezone(TZ).date(),
        DailyMetric.day < end.astimezone(TZ).date(),
    )
    sums = {
        "requests": {key: buckets.zeros() for key in PLATFORMS},
        "errors": {key: buckets.zeros() for key in SERVICES},
        "blocked": {"all": buckets.zeros()},
        "users": {key: buckets.zeros() for key in KEYS},
    }
    days_seen: list[set[Any]] = [set() for _ in range(buckets.count)]
    for row in (await session.execute(stmt)).scalars():
        index = buckets.index(datetime.combine(row.day, datetime.min.time(), TZ))
        if index is None:
            continue
        days_seen[index].add(row.day)
        if row.key in sums.get(row.metric, {}):
            sums[row.metric][row.key][index] += row.value

    users = {
        key: [round(total / len(days)) if days else 0 for total, days in zip(values, days_seen, strict=True)]
        for key, values in sums["users"].items()
    }
    day_count = max(1, len({day for days in days_seen for day in days}))
    return _Series(
        requests=sums["requests"],
        users=users,
        errors=sums["errors"],
        blocked=sums["blocked"]["all"],
        totals_users={key: round(sum(values) / day_count) for key, values in sums["users"].items()},
        latency_p50=[None] * buckets.count,
        latency_p95=[None] * buckets.count,
        server_errors=buckets.zeros(),
    )


async def _raw_series(session: AsyncSession, buckets: _Buckets, period: dict[str, Any]) -> _Series:
    request_rows = await _rows(
        session,
        "SELECT date_bin(:step, ts, :origin), platform, count(*), count(DISTINCT user_id) FROM logs "  # noqa: S608
        f"WHERE {REQUEST} AND ts >= :start AND ts < :end GROUP BY 1, 2",
        **period,
    )
    users = buckets.series([(b, k, u) for b, k, _, u in request_rows], PLATFORMS)
    users |= buckets.series(
        await _rows(
            session,
            "SELECT date_bin(:step, ts, :origin), 'all', count(DISTINCT platform || ':' || user_id) "  # noqa: S608
            f"FROM logs WHERE {REQUEST} AND ts >= :start AND ts < :end GROUP BY 1",
            **period,
        ),
        ("all",),
    )
    errors = buckets.series(
        await _rows(
            session,
            "SELECT date_bin(:step, ts, :origin), service, count(*) FROM logs "
            "WHERE level IN ('error', 'critical') AND ts >= :start AND ts < :end GROUP BY 1, 2",
            **period,
        ),
        SERVICES,
    )
    blocked = buckets.series(
        await _rows(
            session,
            "SELECT date_bin(:step, ts, :origin), 'all', count(*) FROM logs "
            "WHERE event = 'user.bot_blocked' AND ts >= :start AND ts < :end GROUP BY 1",
            **period,
        ),
        ("all",),
    )["all"]

    latency_p50: list[float | None] = [None] * buckets.count
    latency_p95: list[float | None] = [None] * buckets.count
    server_errors = buckets.zeros()
    for bucket, p50, p95, failed in await _rows(
        session,
        "SELECT date_bin(:step, ts, :origin), "
        "percentile_cont(0.5) WITHIN GROUP (ORDER BY (data->>'duration_ms')::float), "
        "percentile_cont(0.95) WITHIN GROUP (ORDER BY (data->>'duration_ms')::float), "
        "count(*) FILTER (WHERE (data->>'status')::int >= 500) FROM logs "
        "WHERE event = 'http.request' AND data->>'client' IN ('telegram', 'vk') "
        "AND ts >= :start AND ts < :end GROUP BY 1",
        **period,
    ):
        index = buckets.index(bucket)
        if index is not None:
            latency_p50[index], latency_p95[index], server_errors[index] = round(p50, 1), round(p95, 1), failed

    totals_rows = await _rows(
        session,
        "SELECT coalesce(platform, 'all'), count(DISTINCT platform || ':' || user_id) FROM logs "  # noqa: S608
        f"WHERE {REQUEST} AND ts >= :start AND ts < :end GROUP BY GROUPING SETS ((platform), ())",
        start=period["start"],
        end=period["end"],
    )
    return _Series(
        requests=buckets.series([(b, k, c) for b, k, c, _ in request_rows], PLATFORMS),
        users=users,
        errors=errors,
        blocked=blocked,
        totals_users=dict.fromkeys(KEYS, 0) | dict(totals_rows),
        latency_p50=latency_p50,
        latency_p95=latency_p95,
        server_errors=server_errors,
    )


async def _active(session: AsyncSession, moment: datetime) -> dict[str, dict[str, int]]:
    """Уникальные пользователи за последние сутки, 7 и 30 дней."""

    rows = await _rows(
        session,
        "SELECT coalesce(platform, 'all'), "  # noqa: S608
        "count(DISTINCT platform || ':' || user_id) FILTER (WHERE ts >= :day), "
        "count(DISTINCT platform || ':' || user_id) FILTER (WHERE ts >= :week), "
        "count(DISTINCT platform || ':' || user_id) "
        f"FROM logs WHERE {REQUEST} AND ts >= :month GROUP BY GROUPING SETS ((platform), ())",
        day=moment - timedelta(days=1),
        week=moment - timedelta(days=7),
        month=moment - timedelta(days=30),
    )
    active = {name: dict.fromkeys(KEYS, 0) for name in ("day", "week", "month")}
    for key, day, week, month in rows:
        active["day"][key], active["week"][key], active["month"][key] = day, week, month
    return active


async def _heatmap(session: AsyncSession, start: datetime) -> list[list[int]]:
    heatmap = [[0] * 24 for _ in range(7)]
    for weekday, hour, count in await _rows(
        session,
        "SELECT extract(isodow FROM ts AT TIME ZONE :tz)::int, "  # noqa: S608
        "extract(hour FROM ts AT TIME ZONE :tz)::int, count(*) "
        f"FROM logs WHERE {REQUEST} AND ts >= :start GROUP BY 1, 2",
        tz=str(TZ),
        start=start,
    ):
        heatmap[weekday - 1][hour] = count
    return heatmap


async def _views(session: AsyncSession, raw: dict[str, Any]) -> tuple[dict[str, list[TopItem]], dict[str, int]]:
    """Что смотрят: топ групп, преподавателей и аудиторий и на какой день."""

    top: dict[str, list[TopItem]] = defaultdict(list)
    for target, name, count in await _rows(
        session,
        "SELECT data->>'target', data->>'name', count(*) FROM logs "
        "WHERE event = 'schedule.requested' AND ts >= :start AND ts < :end GROUP BY 1, 2 ORDER BY 3 DESC",
        **raw,
    ):
        if target and name and len(top[target]) < TOP_SIZE:
            top[target].append(TopItem(name=name, count=count))

    day_kinds = dict(
        await _rows(
            session,
            "SELECT coalesce(data->>'day', 'other'), count(*) FROM logs "
            "WHERE event = 'schedule.requested' AND ts >= :start AND ts < :end GROUP BY 1",
            **raw,
        )
    )
    return dict(top), day_kinds


async def _events(session: AsyncSession, raw: dict[str, Any]) -> tuple[dict[str, int], dict[str, int]]:
    """Команды ботов и неполадки: ограничения Telegram, сбои сети, недоступный бэкенд, упавшие импорты."""

    commands = dict(
        await _rows(
            session,
            "SELECT substr(event, 9), count(*) FROM logs "
            "WHERE event LIKE 'command.%' AND ts >= :start AND ts < :end GROUP BY 1 ORDER BY 2 DESC",
            **raw,
        )
    )
    issues: dict[str, int] = defaultdict(int)
    for event, count in await _rows(
        session,
        "SELECT event, count(*) FROM logs WHERE event = ANY(:events) AND ts >= :start AND ts < :end GROUP BY 1",
        events=list(ISSUES),
        **raw,
    ):
        issues[ISSUES[event]] += count
    return commands, dict(issues)


async def _recent(session: AsyncSession) -> tuple[list[LogOut], list[LogOut]]:
    """Последние ошибки и журнал действий в админке."""

    errors = await session.scalars(
        select(LogRecord).where(LogRecord.level.in_(("error", "critical"))).order_by(LogRecord.ts.desc()).limit(10)
    )
    audit = await session.scalars(
        select(LogRecord)
        .where(LogRecord.data["client"].astext == "panel", LogRecord.event != "http.request")
        .order_by(LogRecord.ts.desc())
        .limit(30)
    )
    return [to_out(record) for record in errors], [to_out(record) for record in audit]


async def get_metrics(session: AsyncSession, range_: MetricsRange) -> MetricsOut:
    spec = RANGES[range_]
    moment = datetime.now(UTC)
    start, end = _window(spec, moment)
    buckets = _Buckets(start, spec.step, spec.count)
    from_rollup = range_ == "365d"
    retention = timedelta(days=config.admin.log_retention_days)
    period = {"step": spec.step, "origin": start, "start": start, "end": end}
    raw = {"start": max(start, moment - retention), "end": end}

    if from_rollup:
        series = await _rollup_series(session, buckets, start, end)
    else:
        series = await _raw_series(session, buckets, period)

    new_users_rows = await _rows(
        session,
        "SELECT date_bin(:step, created_at, :origin), platform::text, count(*) FROM users "
        "WHERE created_at >= :start AND created_at < :end GROUP BY 1, 2",
        **period,
    )
    new_users = buckets.series([(b, k.lower(), v) for b, k, v in new_users_rows], PLATFORMS)

    heatmap_start = moment - min(retention, timedelta(days=30))
    top, day_kinds = await _views(session, raw)
    commands, issues = await _events(session, raw)
    recent_errors, audit = await _recent(session)

    return MetricsOut(
        range=range_,
        bucket=spec.bucket,  # type: ignore[arg-type]
        buckets=[start + spec.step * index for index in range(spec.count)],
        from_rollup=from_rollup,
        requests=series.requests,
        users=series.users,
        new_users=new_users,
        blocked=series.blocked,
        errors=series.errors,
        latency_p50=series.latency_p50,
        latency_p95=series.latency_p95,
        server_errors=series.server_errors,
        totals=Totals(
            requests={key: sum(values) for key, values in series.requests.items()},
            users=series.totals_users,
            new_users={key: sum(values) for key, values in new_users.items()},
            blocked=sum(series.blocked),
            errors={key: sum(values) for key, values in series.errors.items()},
        ),
        active=await _active(session, moment),
        heatmap=await _heatmap(session, heatmap_start),
        heatmap_days=(moment - heatmap_start).days,
        top=top,
        day_kinds=day_kinds,
        commands=commands,
        issues=issues,
        recent_errors=recent_errors,
        audit=audit,
    )
