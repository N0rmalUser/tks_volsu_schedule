import asyncio

import structlog
from vkbottle.bot import BotLabeler, MessageEvent

from app.core.enums import Keyboard, Platform, WeekType
from app.vk.backend import backend, backend_errors, fetch_schedule
from app.vk.markups import days, groups, teachers


router = BotLabeler()
log = structlog.get_logger()


async def _show_schedule(
    event: MessageEvent,
    *,
    keyboard: Keyboard,
    value: int,
    day: int | None = None,
    week: WeekType | None = None,
) -> None:
    """Заменяет сообщение расписанием и клавиатурой дней, затем снимает индикатор загрузки с кнопки.

    Без day и week показывается сегодняшний день.
    """

    text, schedule = await fetch_schedule(keyboard, value, day=day, week=week)
    if schedule is None:
        await event.edit_message(message=text)
    else:
        await event.edit_message(
            message=text,
            keyboard=days(keyboard, schedule.day_of_week, schedule.week_type, value),
        )
    await event.send_empty_answer()


@router.raw_event("message_event", dataclass=MessageEvent, payload_contains={"action": "teachers_page"})
@backend_errors
async def teachers_page(event: MessageEvent) -> None:
    directory = await backend.directory()
    await event.edit_message(message="Выберите преподавателя", keyboard=teachers(directory, event.payload["page"]))
    await event.send_empty_answer()


@router.raw_event("message_event", dataclass=MessageEvent, payload_contains={"action": "select_direction"})
@backend_errors
async def select_direction_handler(event: MessageEvent) -> None:
    direction = event.payload["direction"]
    directory = await backend.directory()

    await event.edit_message(message=f"Выберите группу {direction}", keyboard=groups(directory, direction))
    await event.send_empty_answer()


@router.raw_event("message_event", dataclass=MessageEvent, payload_contains={"action": "default_teachers_page"})
@backend_errors
async def default_teachers_page(event: MessageEvent) -> None:
    directory = await backend.directory()
    await event.edit_message(
        message="Выберите себя из списка",
        keyboard=teachers(directory, event.payload["page"], default=True),
    )
    await event.send_empty_answer()


@router.raw_event("message_event", dataclass=MessageEvent, payload_contains={"action": "default_direction"})
@backend_errors
async def default_direction_handler(event: MessageEvent) -> None:
    direction = event.payload["direction"]
    directory = await backend.directory()

    await event.edit_message(
        message=f"Выберите группу {direction}",
        keyboard=groups(directory, direction, default=True),
    )
    await event.send_empty_answer()


@router.raw_event("message_event", dataclass=MessageEvent, payload_contains={"action": "default_teacher"})
@router.raw_event("message_event", dataclass=MessageEvent, payload_contains={"action": "default_group"})
@backend_errors
async def default_handler(event: MessageEvent) -> None:
    """Устанавливает или сбрасывает (value=0) преподавателя или группу по умолчанию."""

    target = "teacher" if event.payload["action"] == "default_teacher" else "group"
    value = int(event.payload["value"])
    log.info("settings.default_changed", target=target, target_id=value)

    user = await backend.update_user(Platform.VK, event.user_id, **{f"default_{target}_id": value or None})

    if not value:
        text = "Выбор по умолчанию удалён"
    elif target == "teacher" and user.default_teacher:
        text = f"Преподаватель по умолчанию изменён на {user.default_teacher.name}"
    elif user.default_group:
        text = f"Группа по умолчанию изменена на {user.default_group.name}"
    else:
        text = "Выбор по умолчанию изменён"

    await event.edit_message(message=text)
    await event.send_empty_answer()


@router.raw_event("message_event", dataclass=MessageEvent, payload_contains={"action": "teacher"})
@router.raw_event("message_event", dataclass=MessageEvent, payload_contains={"action": "group"})
@backend_errors
async def target_handler(event: MessageEvent) -> None:
    """Запоминает выбранную группу или преподавателя и показывает расписание на сегодня."""

    is_teacher = event.payload["action"] == "teacher"
    value = int(event.payload["value"])
    field = "teacher_id" if is_teacher else "group_id"

    log.info("schedule.target_selected", target=event.payload["action"], value=value)
    await asyncio.gather(
        backend.update_user(Platform.VK, event.user_id, **{field: value}),
        _show_schedule(event, keyboard=Keyboard.TEACHER if is_teacher else Keyboard.STUDENT, value=value),
    )


@router.raw_event("message_event", dataclass=MessageEvent, payload_contains={"action": "room"})
@backend_errors
async def room_handler(event: MessageEvent) -> None:
    value = int(event.payload["value"])

    log.info("schedule.target_selected", target="room", value=value)
    await _show_schedule(event, keyboard=Keyboard.ROOM, value=value)


@router.raw_event("message_event", dataclass=MessageEvent, payload_contains={"action": "week"})
@router.raw_event("message_event", dataclass=MessageEvent, payload_contains={"action": "day"})
@backend_errors
async def day_handler(event: MessageEvent) -> None:
    """Обрабатывает выбор дня недели и переключение числителя/знаменателя."""

    keyboard = Keyboard(event.payload["keyboard_type"])
    day = int(event.payload["day"])
    week = WeekType(event.payload["week"])
    value = int(event.payload["value"])

    log.info("schedule.view", target=keyboard, target_id=value, week=week, day=day)
    await _show_schedule(event, keyboard=keyboard, value=value, day=day, week=week)


@router.raw_event("message_event", dataclass=MessageEvent, payload_contains={"action": "ignore"})
async def ignore_handler(event: MessageEvent) -> None:
    await event.show_snackbar("Сейчас эта неделя")
