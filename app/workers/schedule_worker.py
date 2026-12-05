import asyncio

import structlog
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.common.schedule_update import update_college_schedule
from app.core.config import config
from app.core.constants import TZ
from app.core.logging_config import setup_logging


log = structlog.get_logger()


async def scheduled_update() -> None:
    try:
        await update_college_schedule()
    except Exception:
        log.exception("schedule.automatic_update_failed")


async def main() -> None:
    setup_logging()

    scheduler = AsyncIOScheduler(timezone=TZ)
    scheduler.add_job(
        scheduled_update,
        trigger=CronTrigger.from_crontab(config.college_cron, timezone=TZ),
        id="college_schedule_update",
        max_instances=1,
        coalesce=True,
    )

    scheduler.start()
    log.info("worker.started", cron=config.college_cron)

    try:
        await asyncio.Event().wait()
    finally:
        scheduler.shutdown(wait=False)


if __name__ == "__main__":
    asyncio.run(main())
