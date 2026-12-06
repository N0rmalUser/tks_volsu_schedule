import structlog
from vkbottle.bot import BotLabeler, Message

from app.core.enums import Keyboard, Platform, UserRole
from app.vk.backend import backend, backend_errors, fetch_schedule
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
@backend_errors
async def start_handler(msg: Message) -> None:
    log.info("command.start")
    user = await backend.ensure_user(Platform.VK, msg.from_id)
    directory = await backend.directory()
    is_teacher = user.role == UserRole.TEACHER

    await msg.answer(message="Привет!\n", keyboard=teacher_menu() if is_teacher else group_menu())
    await msg.answer(message="Выбери себя:", keyboard=teachers(directory) if is_teacher else directions(directory))


@router.message(command="help")
async def help_handler(msg: Message) -> None:
    log.info("command.help")
    await msg.answer(HELP_TEXT)


@router.message(command="default")
@backend_errors
async def default_handler(msg: Message) -> None:
    """Предлагает выбрать преподавателя или группу по умолчанию."""

    log.info("command.default")
    user = await backend.ensure_user(Platform.VK, msg.from_id)
    directory = await backend.directory()
    is_teacher = user.role == UserRole.TEACHER

    await msg.answer(
        "Выберите себя из списка",
        keyboard=teachers(directory, default=True) if is_teacher else directions(directory, default=True),
    )


@router.message(text="Расписание на сегодня")
@backend_errors
async def schedule_handler(msg: Message) -> None:
    user = await backend.ensure_user(Platform.VK, msg.from_id)
    is_teacher = user.role == UserRole.TEACHER

    if not user.default_id:
        directory = await backend.directory()
        await msg.answer(
            f"Сначала выберите {'ФИО преподавателя' if is_teacher else 'группу'}, нажав на соответствующую кнопку.",
            keyboard=teachers(directory) if is_teacher else directions(directory),
        )
        return

    keyboard = Keyboard.TEACHER if is_teacher else Keyboard.STUDENT
    text, schedule = await fetch_schedule(keyboard, user.default_id)
    if schedule is None:
        await msg.answer(text)
        return

    log.info(
        "schedule.view",
        target=user.role,
        target_id=user.default_id,
        week=schedule.week_type,
        day=schedule.day_of_week,
    )
    await msg.answer(
        text,
        keyboard=days(
            keyboard_type=keyboard,
            week=schedule.week_type,
            day=schedule.day_of_week,
            value=user.default_id,
        ),
    )


@router.message(text="Кабинеты")
@backend_errors
async def rooms_handler(msg: Message) -> None:
    await msg.answer("Выберите кабинет", keyboard=rooms(await backend.directory()))


@router.message(text="Группы")
@backend_errors
async def groups_handler(msg: Message) -> None:
    await msg.answer("Выберите группу", keyboard=directions(await backend.directory()))


@router.message(text="Преподаватели")
@backend_errors
async def teachers_handler(msg: Message) -> None:
    await msg.answer("Выберите преподавателя", keyboard=teachers(await backend.directory()))
