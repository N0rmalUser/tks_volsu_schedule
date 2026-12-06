import asyncio

import structlog
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.clients.backend import BackendError, BackendUnavailableError, create_backend_client
from app.clients.telemetry import start_telemetry, stop_telemetry
from app.core import config
from app.core.constants import TZ
from app.core.logging_config import setup_logging


log = structlog.get_logger()

backend = create_backend_client("worker")


async def scheduled_update() -> None:
    try:
        result = await backend.import_college()
    except BackendError, BackendUnavailableError:
        log.exception("schedule.automatic_update_failed")
        return

    log.info("schedule.automatic_update_done", rows=result.rows)


async def main() -> None:
    setup_logging("worker")

    scheduler = AsyncIOScheduler(timezone=TZ)
    scheduler.add_job(
        scheduled_update,
        trigger=CronTrigger.from_crontab(config.worker.college_cron, timezone=TZ),
        id="college_schedule_update",
        max_instances=1,
        coalesce=True,
    )

    scheduler.start()
    log.info("worker.started", cron=config.worker.college_cron, backend_url=config.api.backend_url)

    telemetry = start_telemetry(backend)
    try:
        await asyncio.Event().wait()
    finally:
        scheduler.shutdown(wait=False)
        await stop_telemetry(telemetry)
        await backend.close()


if __name__ == "__main__":
    asyncio.run(main())
