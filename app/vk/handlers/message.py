import structlog
from vkbottle.bot import BotLabeler, Message

from app.common.utils import get_schedule, get_today
from app.core.enums import Keyboard, Platform, UserRole
from app.database.session import session_scope
from app.services.user import UserService
from app.vk.markups import days, directions, group_menu, rooms, teacher_menu, teachers


router = BotLabeler()
log = structlog.get_logger()

HELP_TEXT = """
Привет, это бот расписания кафедры ТКС в VK!

Кнопка «Расписание на сегодня» показывает расписание на сегодня для выбранной группы или преподавателя.
Кнопки «Группы» и «Преподаватели» (а у преподавателей ещё и «Кабинеты») открывают соответствующие меню выбора.
Из-за ограничения VK в 10 кнопок список преподавателей разбит на страницы, а группы — по направлениям.
Команда /default задаёт группу или преподавателя по умолчанию.

✅ показывает выбранную неделю, для смены недели нажмите кнопку с ➡️
"""


@router.message(text=["/start", "Начать"])
async def start_handler(msg: Message) -> None:
    log.info("command.start")
    async with session_scope() as session:
        service = await UserService.create(session, Platform.VK, msg.from_id)
        is_teacher = service.get_user_role() == UserRole.TEACHER

    await msg.answer(message="Привет!\n", keyboard=teacher_menu() if is_teacher else group_menu())
    await msg.answer(message="Выбери себя:", keyboard=teachers() if is_teacher else directions())


@router.message(command="help")
async def help_handler(msg: Message) -> None:
    log.info("command.help")
    await msg.answer(HELP_TEXT)


@router.message(command="default")
async def default_handler(msg: Message) -> None:
    """Предлагает выбрать преподавателя или группу по умолчанию."""

    log.info("command.default")
    async with session_scope() as session:
        service = await UserService.create(session, Platform.VK, msg.from_id)
        is_teacher = service.get_user_role() == UserRole.TEACHER

    await msg.answer(
        "Выберите себя из списка",
        keyboard=teachers(default=True) if is_teacher else directions(default=True),
    )


@router.message(text="Расписание на сегодня")
async def schedule_handler(msg: Message) -> None:
    async with session_scope() as session:
        service = await UserService.create(session, Platform.VK, msg.from_id)
        role = service.get_user_role()
        entity_id = service.get_default_id()

    day, week = get_today()

    if not entity_id:
        await msg.answer(
            f"Сначала выберите {'ФИО преподавателя' if role == UserRole.TEACHER else 'группу'}, "
            f"нажав на соответствующую кнопку.",
            keyboard=teachers() if role == UserRole.TEACHER else directions(),
        )
        return

    log.info("schedule.view", target=role, target_id=entity_id, week=week, day=day)

    keyboard = Keyboard.TEACHER if role == UserRole.TEACHER else Keyboard.STUDENT
    await msg.answer(
        await get_schedule(target=keyboard, day=day, week=week, value=entity_id),
        keyboard=days(keyboard_type=keyboard, week=week, day=day, value=entity_id),
    )


@router.message(text="Кабинеты")
async def rooms_handler(msg: Message) -> None:
    await msg.answer("Выберите кабинет", keyboard=rooms())


@router.message(text="Группы")
async def groups_handler(msg: Message) -> None:
    await msg.answer("Выберите группу", keyboard=directions())


@router.message(text="Преподаватели")
async def teachers_handler(msg: Message) -> None:
    await msg.answer("Выберите преподавателя", keyboard=teachers())
