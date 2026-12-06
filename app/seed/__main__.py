import asyncio

from app.core.logging_config import setup_logging
from app.services import schedule_config
from app.services.schedule import ScheduleService


async def main() -> None:
    setup_logging()

    await schedule_config.import_from_file()
    await schedule_config.load()
    await ScheduleService().init_schedule()


if __name__ == "__main__":
    asyncio.run(main())
