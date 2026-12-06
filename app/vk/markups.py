from vkbottle import Callback, Keyboard, KeyboardButtonColor, Text

from app.core.constants import DAYS_SHORT
from app.core.enums import Keyboard as ScheduleTarget, WeekType
from app.schemas.api import Directory


TEACHERS_PER_PAGE = 8
# Меньше на одну строку: остаётся место под кнопку «Очистить».
DEFAULT_TEACHERS_PER_PAGE = 6


def group_menu() -> str:
    keyboard = Keyboard()
    keyboard.add(Text("Расписание на сегодня"), color=KeyboardButtonColor.POSITIVE)
    keyboard.row()
    keyboard.add(Text("Группы"))
    keyboard.add(Text("Преподаватели"))
    return keyboard.get_json()


def teacher_menu() -> str:
    keyboard = Keyboard()
    keyboard.add(Text("Расписание на сегодня"), color=KeyboardButtonColor.POSITIVE)
    keyboard.row()
    keyboard.add(Text("Группы"))
    keyboard.add(Text("Преподаватели"))
    keyboard.add(Text("Кабинеты"))
    return keyboard.get_json()


def days(keyboard_type: ScheduleTarget, day: int, week: WeekType, value: int) -> str:
    keyboard = Keyboard(inline=True)

    for index, (day_of_week, label) in enumerate(DAYS_SHORT.items(), start=1):
        keyboard.add(
            Callback(
                label=label,
                payload={
                    "action": "day",
                    "keyboard_type": keyboard_type,
                    "day": day_of_week.value,
                    "week": week,
                    "value": value,
                },
            ),
        )

        if index % 3 == 0:
            keyboard.row()

    if week == WeekType.ODD:
        active_week_text, next_week, next_week_text = "✅ Числитель", WeekType.EVEN, "Знаменатель ➡️"
    elif week == WeekType.EVEN:
        active_week_text, next_week, next_week_text = "✅ Знаменатель", WeekType.ODD, "Числитель ➡️"
    else:
        keyboard.add(Callback("Неизвестная неделя", {"action": "ignore"}))
        return keyboard.get_json()

    keyboard.add(Callback(active_week_text, {"action": "ignore"}), color=KeyboardButtonColor.POSITIVE)
    keyboard.add(
        Callback(
            next_week_text,
            {
                "action": "week",
                "keyboard_type": keyboard_type,
                "week": next_week,
                "day": day,
                "value": value,
            },
        ),
    )
    return keyboard.get_json()


def rooms(directory: Directory) -> str:
    keyboard = Keyboard(inline=True)

    for i, room in enumerate(directory.rooms, start=1):
        keyboard.add(Callback(label=room.name, payload={"action": "room", "value": room.id}))
        if i % 3 == 0:
            keyboard.row()

    return keyboard.get_json()


def teachers(directory: Directory, page: int = 0, *, default: bool = False) -> str:
    """Клавиатура выбора преподавателя с пагинацией.

    В режиме default (команда /default) показываются все сотрудники, включая сотрудников-студентов,
    а внизу добавляется кнопка «Очистить». Чтобы уложиться в лимит VK в 10 кнопок, на странице меньше преподавателей.
    """

    keyboard = Keyboard(inline=True)
    all_teachers = directory.teachers if default else [t for t in directory.teachers if t.is_teacher]
    per_page = DEFAULT_TEACHERS_PER_PAGE if default else TEACHERS_PER_PAGE
    action = "default_teacher" if default else "teacher"
    page_action = "default_teachers_page" if default else "teachers_page"

    start = page * per_page
    end = start + per_page

    for i, teacher in enumerate(all_teachers[start:end], start=1):
        keyboard.add(
            Callback(label=teacher.name, payload={"action": action, "value": teacher.id}),
        )
        if i % 2 == 0:
            keyboard.row()

    keyboard.row()

    if page > 0:
        keyboard.add(Callback("⬅️ Назад", {"action": page_action, "page": page - 1}))

    if end < len(all_teachers):
        keyboard.add(Callback("Вперёд ➡️", {"action": page_action, "page": page + 1}))

    if default:
        keyboard.row()
        keyboard.add(
            Callback("Очистить", {"action": "default_teacher", "value": 0}),
            color=KeyboardButtonColor.NEGATIVE,
        )

    return keyboard.get_json()


def get_direction(group: str) -> str:
    """Возвращает направление группы: часть названия до дефиса или до первого пробела."""

    if "-" in group:
        return group.split("-", 1)[0].strip()
    parts = group.split()
    return parts[0] if parts else ""


def get_directions_from_groups(directory: Directory) -> list[str]:
    directions_list = (get_direction(group.name) for group in directory.groups)
    return list(dict.fromkeys(direction for direction in directions_list if direction))


def directions(directory: Directory, *, default: bool = False) -> str:
    """Клавиатура выбора направления. В режиме default внизу добавляется кнопка «Очистить»."""

    keyboard = Keyboard(inline=True)
    action = "default_direction" if default else "select_direction"

    for i, direction in enumerate(get_directions_from_groups(directory), start=1):
        keyboard.add(
            Callback(
                label=direction,
                payload={"action": action, "direction": direction},
            ),
        )
        if i % 3 == 0:
            keyboard.row()

    if default:
        keyboard.row()
        keyboard.add(
            Callback("Очистить", {"action": "default_group", "value": 0}),
            color=KeyboardButtonColor.NEGATIVE,
        )

    return keyboard.get_json()


def groups(directory: Directory, direction: str, *, default: bool = False) -> str:
    keyboard = Keyboard(inline=True)
    action = "default_group" if default else "group"

    for group in directory.groups:
        if get_direction(group.name) != direction:
            continue

        # Первая группа курса начинает новую строку, чтобы курсы не смешивались.
        if group.name.endswith("1"):
            keyboard.row()

        keyboard.add(
            Callback(
                label=group.name,
                payload={"action": action, "value": group.id},
            ),
        )

    return keyboard.get_json()
