from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


ClientService = Literal["telegram", "vk", "worker"]
SERVICES = ("backend", "telegram", "vk", "worker")


class LogIn(BaseModel):
    ts: datetime
    level: str = Field(max_length=10)
    event: str = Field(max_length=100)
    platform: str | None = Field(default=None, max_length=10)
    user_id: int | None = None
    data: dict[str, Any] = Field(default_factory=dict)


class LogBatch(BaseModel):
    service: ClientService
    records: list[LogIn] = Field(max_length=1000)


class HeartbeatIn(BaseModel):
    service: ClientService


class TelemetryAck(BaseModel):
    accepted: int = 0


class LogOut(BaseModel):
    id: int
    ts: datetime
    service: str
    level: str
    event: str
    platform: str | None
    user_id: int | None
    data: dict[str, Any]


class LogPage(BaseModel):
    items: list[LogOut] = Field(description="Новые сверху.")
    has_more: bool


class ServiceStatus(BaseModel):
    service: str
    alive: bool
    last_seen: datetime | None
    started_at: datetime | None
    restarts_7d: int
    uptime: list[float | None] = Field(description="Доля минут с пульсом по часам за сутки, старые слева.")


class ImportStatus(BaseModel):
    kind: Literal["college", "university"]
    last_ok: datetime | None
    rows: int | None
    last_error_at: datetime | None
    last_error: str | None


class StatusOut(BaseModel):
    now: datetime
    services: list[ServiceStatus]
    imports: list[ImportStatus]


MetricsRange = Literal["24h", "7d", "30d", "365d"]


class TopItem(BaseModel):
    name: str
    count: int


class Totals(BaseModel):
    requests: dict[str, int]
    users: dict[str, int]
    new_users: dict[str, int]
    blocked: int
    errors: dict[str, int]


class MetricsOut(BaseModel):
    range: MetricsRange
    bucket: Literal["hour", "6h", "day", "week"]
    buckets: list[datetime] = Field(description="Начала интервалов.")
    from_rollup: bool = Field(description="True — данные из дневных итогов (год): пользователи — средние за день.")

    requests: dict[str, list[int]]
    users: dict[str, list[int]]
    new_users: dict[str, list[int]]
    blocked: list[int]
    errors: dict[str, list[int]]
    latency_p50: list[float | None]
    latency_p95: list[float | None]
    server_errors: list[int]

    totals: Totals
    active: dict[str, dict[str, int]] = Field(description="Уникальные пользователи за день, неделю и месяц.")
    heatmap: list[list[int]] = Field(description="7 дней недели × 24 часа, понедельник первый.")
    heatmap_days: int
    top: dict[str, list[TopItem]]
    day_kinds: dict[str, int]
    commands: dict[str, int]
    issues: dict[str, int]
    recent_errors: list[LogOut]
    audit: list[LogOut]
