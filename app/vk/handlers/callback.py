import structlog
from vkbottle.bot import BotLabeler, MessageEvent

from app.common.utils import get_schedule, get_today
from app.core.enums import Keyboard, Platform, WeekType
from app.database.session import session_scope
from app.services.user import UserService
from app.vk.markups import days, groups, teachers


router = BotLabeler()
log = structlog.get_logger()


async def _show_schedule(event: MessageEvent, *, keyboard: Keyboard, day: int, week: WeekType, value: int) -> None:
    """Заменяет сообщение расписанием и клавиатурой дней, затем снимает индикатор загрузки с кнопки."""

    text = await get_schedule(target=keyboard, day=day, week=week, value=value)
    await event.edit_message(
        message=text,
        keyboard=days(keyboard, day, week, value),
    )
    await event.send_empty_answer()


@router.raw_event("message_event", dataclass=MessageEvent, payload_contains={"action": "teachers_page"})
async def teachers_page(event: MessageEvent) -> None:
    await event.edit_message(message="Выберите преподавателя", keyboard=teachers(event.payload["page"]))
    await event.send_empty_answer()


@router.raw_event("message_event", dataclass=MessageEvent, payload_contains={"action": "select_direction"})
async def select_direction_handler(event: MessageEvent) -> None:
    direction = event.payload["direction"]

    await event.edit_message(message=f"Выберите группу {direction}", keyboard=groups(direction))
    await event.send_empty_answer()


@router.raw_event("message_event", dataclass=MessageEvent, payload_contains={"action": "teacher"})
async def teacher_handler(event: MessageEvent) -> None:
    day, week = get_today()
    value = int(event.payload["value"])

    async with session_scope() as session:
        service = await UserService.create(session, Platform.VK, event.user_id)
        await service.set_teacher(value)

    log.info("schedule.target_selected", target="teacher", day=day, week=week, value=value)
    await _show_schedule(event, keyboard=Keyboard.TEACHER, day=day, week=week, value=value)


@router.raw_event("message_event", dataclass=MessageEvent, payload_contains={"action": "group"})
async def group_handler(event: MessageEvent) -> None:
    day, week = get_today()
    value = int(event.payload["value"])

    async with session_scope() as session:
        service = await UserService.create(session, Platform.VK, event.user_id)
        await service.set_group(value)

    log.info("schedule.target_selected", target="group", day=day, week=week, value=value)
    await _show_schedule(event, keyboard=Keyboard.STUDENT, day=day, week=week, value=value)


@router.raw_event("message_event", dataclass=MessageEvent, payload_contains={"action": "room"})
async def room_handler(event: MessageEvent) -> None:
    day, week = get_today()
    value = int(event.payload["value"])

    log.info("schedule.target_selected", target="room", day=day, week=week, value=value)
    await _show_schedule(event, keyboard=Keyboard.ROOM, day=day, week=week, value=value)


@router.raw_event("message_event", dataclass=MessageEvent, payload_contains={"action": "week"})
@router.raw_event("message_event", dataclass=MessageEvent, payload_contains={"action": "day"})
async def day_handler(event: MessageEvent) -> None:
    """Обрабатывает выбор дня недели и переключение числителя/знаменателя."""

    keyboard = Keyboard(event.payload["keyboard_type"])
    day = int(event.payload["day"])
    week = WeekType(event.payload["week"])
    value = int(event.payload["value"])

    log.info("schedule.view", target=keyboard, target_id=value, week=week, day=day)
    await _show_schedule(event, keyboard=keyboard, day=day, week=week, value=value)


@router.raw_event("message_event", dataclass=MessageEvent, payload_contains={"action": "ignore"})
async def ignore_handler(event: MessageEvent) -> None:
    await event.show_snackbar("Сейчас эта неделя")
