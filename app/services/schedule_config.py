import structlog

from app.database.repository.setting import SettingRepository
from app.database.session import session_scope
from app.schemas.settings import ScheduleConfig


log = structlog.get_logger()

KEY = "schedule"

_current: ScheduleConfig | None = None


def current() -> ScheduleConfig:
    if _current is None:
        raise RuntimeError("Справочники расписания не загружены: вызовите schedule_config.load()")
    return _current


async def load() -> ScheduleConfig:
    """Читает справочники из базы."""

    global _current  # noqa: PLW0603

    async with session_scope() as session:
        value = await SettingRepository(session).get(KEY)
    if value is None:
        log.warning("schedule_config.empty", detail="Справочники ещё не заполнены: заполните их в админке")
        _current = ScheduleConfig(numerator=1, groups=[], teachers=[], rooms=[])
        return _current

    _current = ScheduleConfig.model_validate(value)
    return _current


async def save(schedule_config: ScheduleConfig) -> None:
    global _current  # noqa: PLW0603

    async with session_scope() as session:
        await SettingRepository(session).set(KEY, schedule_config.model_dump(mode="json"))
    _current = schedule_config
