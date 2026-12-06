import json
import logging
import re
from collections import deque
from datetime import datetime
from typing import Any

from app.core.constants import TZ


# Логгер самой отправки: его записи в базу не попадают, иначе сбой отправки порождал бы новые записи без конца.
TELEMETRY_LOGGER = "telemetry"

# Сторонние логгеры, которые шумят и ничего не дают графикам.
SKIPPED_LOGGERS = ("uvicorn.access", "sqlalchemy", "apscheduler.executors", "aiohttp.access")

MAX_EVENT_LENGTH = 100
_EVENT_NAME = re.compile(r"^[a-z0-9_]+(\.[a-z0-9_]+)*$")


def to_row(service: str, entry: dict[str, Any]) -> dict[str, Any]:
    """Запись structlog (уже словарь) → строка таблицы logs."""

    entry = dict(entry)
    event = str(entry.pop("event", ""))
    logger = entry.get("logger")
    # Свои события — имена вида schedule.view. Сообщения сторонних библиотек («Start polling») группируются
    # по имени логгера, а текст остаётся в data.message.
    if not _EVENT_NAME.match(event) or len(event) > MAX_EVENT_LENGTH:
        entry["message"] = event
        # uvicorn пишет обычные сообщения в логгер uvicorn.error — имя сбивало бы с толку.
        event = str(logger or "message").removesuffix(".error")[:MAX_EVENT_LENGTH]

    timestamp = entry.pop("timestamp", None)
    try:
        ts = datetime.fromisoformat(timestamp) if timestamp else datetime.now(TZ)
    except ValueError:
        ts = datetime.now(TZ)

    user_id = entry.pop("user_id", None)
    platform = entry.pop("platform", None)
    # Админ поменял пользователя из панели: запись относится к тому, кого меняли.
    if user_id is None and isinstance(entry.get("platform_user_id"), int):
        user_id = entry["platform_user_id"]
    return {
        "ts": ts,
        "service": service,
        "level": str(entry.pop("level", "info")).lower(),
        "event": event,
        "platform": str(platform) if platform else None,
        "user_id": user_id if isinstance(user_id, int) else None,
        "data": entry,
    }


class LogBuffer(logging.Handler):
    """Копит записи логов для отправки. Сам ничего не отправляет: take() забирает накопленное."""

    def __init__(self, service: str, max_records: int = 20_000) -> None:
        super().__init__(level=logging.INFO)
        self.service = service
        self._records: deque[dict[str, Any]] = deque(maxlen=max_records)

    def emit(self, record: logging.LogRecord) -> None:
        if record.name == TELEMETRY_LOGGER or record.name.startswith(SKIPPED_LOGGERS):
            return
        try:
            # Тот же форматтер, что и у stdout, отдаёт JSON — так в базе ровно то же, что в docker logs.
            entry = json.loads(self.format(record))
            self._records.append(to_row(self.service, entry))
        except Exception:
            self.handleError(record)

    def take(self, limit: int) -> list[dict[str, Any]]:
        batch = []
        while self._records and len(batch) < limit:
            batch.append(self._records.popleft())
        return batch

    def __len__(self) -> int:
        return len(self._records)


_buffer: LogBuffer | None = None


def get_buffer() -> LogBuffer | None:
    """Буфер, если setup_logging вызван с именем сервиса."""

    return _buffer


def install(service: str, formatter: logging.Formatter) -> LogBuffer:
    global _buffer  # noqa: PLW0603
    _buffer = LogBuffer(service)
    _buffer.setFormatter(formatter)
    logging.getLogger().addHandler(_buffer)
    return _buffer
