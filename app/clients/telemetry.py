import asyncio
import contextlib
import time
from typing import Any

import structlog

from app.clients.backend import BackendClient, BackendError, BackendUnavailableError
from app.core.log_buffer import TELEMETRY_LOGGER, get_buffer


log = structlog.get_logger(TELEMETRY_LOGGER)

FLUSH_INTERVAL = 3
HEARTBEAT_INTERVAL = 30
BATCH_SIZE = 500


class _Sender:
    def __init__(self, backend: BackendClient) -> None:
        self.backend = backend
        # Пачка, которую не удалось отправить: уходит первой при следующей попытке.
        self.pending: list[dict[str, Any]] = []
        self.failing = False

    async def flush(self) -> None:
        buffer = get_buffer()
        if buffer is None:
            return
        while True:
            batch = self.pending or buffer.take(BATCH_SIZE)
            if not batch:
                return
            try:
                await self.backend.send_logs(batch)
            except (BackendError, BackendUnavailableError) as error:
                self.pending = batch
                self._report(error)
                return
            self.pending = []
            self._recovered()

    async def heartbeat(self) -> None:
        try:
            await self.backend.heartbeat()
        except (BackendError, BackendUnavailableError) as error:
            self._report(error)

    def _report(self, error: Exception) -> None:
        # Один раз на сбой, а не каждые 3 секунды.
        if not self.failing:
            self.failing = True
            log.warning("telemetry.send_failed", error=str(error))

    def _recovered(self) -> None:
        if self.failing:
            self.failing = False
            log.info("telemetry.send_recovered")


async def run_telemetry(backend: BackendClient) -> None:
    """Работает, пока сервис не остановят. Запускайте через asyncio.create_task."""

    sender = _Sender(backend)
    next_heartbeat = 0.0
    try:
        while True:
            if time.monotonic() >= next_heartbeat:
                await sender.heartbeat()
                next_heartbeat = time.monotonic() + HEARTBEAT_INTERVAL
            await sender.flush()
            await asyncio.sleep(FLUSH_INTERVAL)
    except asyncio.CancelledError:
        await sender.flush()
        raise


def start_telemetry(backend: BackendClient) -> asyncio.Task[None]:
    return asyncio.create_task(run_telemetry(backend), name="telemetry")


async def stop_telemetry(task: asyncio.Task[None]) -> None:
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError, TimeoutError):
        await asyncio.wait_for(task, timeout=5)
