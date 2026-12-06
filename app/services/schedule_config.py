import structlog

from app.core.config import ROOT_PATH
from app.database.repository.setting import SettingRepository
from app.database.session import session_scope
from app.schemas.settings import ScheduleConfig


log = structlog.get_logger()

KEY = "schedule"
SEED_FILE = ROOT_PATH / "schedule.json"

_current: ScheduleConfig | None = None


def current() -> ScheduleConfig:
    if _current is None:
        raise RuntimeError("Справочники расписания не загружены: вызовите schedule_config.load()")
    return _current


async def load() -> ScheduleConfig:
    """Читает справочники из базы. Если их там нет, значит, seed ещё не запускался."""

    global _current  # noqa: PLW0603

    async with session_scope() as session:
        value = await SettingRepository(session).get(KEY)
    if value is None:
        raise RuntimeError("В базе нет справочников расписания: запустите seed (он импортирует schedule.json)")

    _current = ScheduleConfig.model_validate(value)
    return _current


async def save(schedule_config: ScheduleConfig) -> None:
    global _current  # noqa: PLW0603

    async with session_scope() as session:
        await SettingRepository(session).set(KEY, schedule_config.model_dump(mode="json"))
    _current = schedule_config


async def import_from_file() -> bool:
    """Один раз переносит schedule.json в базу. Если справочники уже в базе, файл не читается.

    Возвращает True, если импорт был.
    """

    async with session_scope() as session:
        repository = SettingRepository(session)
        if await repository.get(KEY) is not None:
            return False

        if not SEED_FILE.is_file():
            raise RuntimeError("В базе нет справочников: скопируйте schedule.example.json в schedule.json и заполните")
        schedule_config = ScheduleConfig.model_validate_json(SEED_FILE.read_text(encoding="utf-8"))
        imported = await repository.add_if_missing(KEY, schedule_config.model_dump(mode="json"))

    if imported:
        log.info("schedule_config.imported_from_file")
    return imported
