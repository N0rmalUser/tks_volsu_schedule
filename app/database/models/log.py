from datetime import date, datetime
from typing import Any

from sqlalchemy import BigInteger, Date, DateTime, Index, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class LogRecord(Base):
    """Запись лога любого сервиса. Хранится LOG_RETENTION_DAYS дней, из неё строятся графики в админке."""

    __tablename__ = "logs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    service: Mapped[str] = mapped_column(String(20), nullable=False)
    level: Mapped[str] = mapped_column(String(10), nullable=False)
    event: Mapped[str] = mapped_column(String(100), nullable=False)
    platform: Mapped[str | None] = mapped_column(String(10))
    user_id: Mapped[int | None] = mapped_column(BigInteger)
    data: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    __table_args__ = (
        Index("ix_logs_ts", "ts"),
        Index("ix_logs_event_ts", "event", "ts"),
        Index("ix_logs_user", "platform", "user_id", "ts"),
    )


class Heartbeat(Base):
    """Минуты, в которые сервис был жив. Из них строится полоска доступности за сутки."""

    __tablename__ = "heartbeats"

    service: Mapped[str] = mapped_column(String(20), primary_key=True)
    minute: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)


class DailyMetric(Base):
    """Итоги дня для графиков за год: сырые логи удаляются, а эти строки остаются.

    metric — requests, users, errors, blocked; key — платформа или сервис (all — по всем).
    """

    __tablename__ = "daily_metrics"

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    metric: Mapped[str] = mapped_column(String(30), primary_key=True)
    key: Mapped[str] = mapped_column(String(30), primary_key=True)
    value: Mapped[int] = mapped_column(Integer, nullable=False)
