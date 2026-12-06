import re

from app.core.constants import DAY_NAMES, DEFAULT_TIME_SYMBOL, LESSON_BY_NUMBER, LESSON_LABELS, TIME_SYMBOLS
from app.core.enums import Keyboard, WeekType
from app.schemas.api import DaySchedule, TeacherDaySchedule
from app.schemas.schedule import ScheduleEntry


WEEK_NAMES = {
    WeekType.ODD: "Числитель",
    WeekType.EVEN: "Знаменатель",
}
NO_LESSONS_TEXT = "В этот день пар нет!"


def get_time_symbol(hour: int) -> str:
    """Возвращает эмодзи часов для часа начала пары."""

    return TIME_SYMBOLS.get(hour, DEFAULT_TIME_SYMBOL)


def get_lesson_label(lesson_type: str) -> str:
    """Возвращает полное название типа пары по сокращению."""

    lesson_type = lesson_type.lower()

    for patterns, label in LESSON_LABELS:
        if any(pattern in lesson_type for pattern in patterns):
            return label

    return ""


def _lesson_header(entry: ScheduleEntry, room_mark: str | None = None) -> tuple[str, str]:
    """Возвращает строку с временем и типом пары и название предмета без пометки о типе."""

    subject = entry.subject or ""
    lesson_type = re.search(r"\(([^)]*)\)", subject)
    label = get_lesson_label(lesson_type.group(1)) if lesson_type else ""
    subject_name = re.sub(r"\([^)]*\)", "", subject).strip()

    lesson = LESSON_BY_NUMBER[entry.lesson_number]
    time = f"{lesson.start:%H:%M}-{lesson.end:%H:%M}"
    mark = f"   {room_mark}" if room_mark is not None else ""

    return f"{get_time_symbol(lesson.start.hour)} {time}{mark}   {label}\n", subject_name


def _subgroup_line(entry: ScheduleEntry, emoji: str) -> str:
    return f"{emoji} Подгруппа: {entry.subgroup}\n" if entry.subgroup else ""


class ScheduleFormatter:
    @staticmethod
    def from_api(target: Keyboard, schedule: DaySchedule) -> str:
        """Форматирует расписание, полученное от бэкенда."""

        day, week, name = schedule.day_of_week, schedule.week_type, schedule.target.name

        if target == Keyboard.TEACHER and isinstance(schedule, TeacherDaySchedule):
            teacher_entries = [(lesson.to_entry(day), lesson.is_own) for lesson in schedule.lessons]
            return ScheduleFormatter.teacher(day_of_week=day, week_type=week, entries=(name, teacher_entries))

        entries = [lesson.to_entry(day) for lesson in schedule.lessons]
        if target == Keyboard.ROOM:
            return ScheduleFormatter.room(day_of_week=day, week_type=week, entries=(name, entries))
        return ScheduleFormatter.group(day_of_week=day, week_type=week, entries=(name, entries))

    @staticmethod
    def _header(title: str, day: int, week: WeekType) -> str:
        return f"{DAY_NAMES[day]}       {WEEK_NAMES.get(week, '')}\n{title}\n\n"

    @staticmethod
    def group(*, day_of_week: int, week_type: WeekType, entries: tuple[str, list[ScheduleEntry]]) -> str:
        group_name, schedule_entries = entries
        text = ScheduleFormatter._header(group_name, day_of_week, week_type)

        if not schedule_entries:
            return text + NO_LESSONS_TEXT

        for e in schedule_entries:
            header, subject = _lesson_header(e)
            text += f"{header}📖 {subject}\n{_subgroup_line(e, '👫')}👨‍🏫 {e.teacher}\n🏠 {e.room}\n\n"

        return text

    @staticmethod
    def teacher(
        *,
        day_of_week: int,
        week_type: WeekType,
        entries: tuple[str, list[tuple[ScheduleEntry, bool]]],
    ) -> str:
        """Форматирует расписание преподавателя. Второй элемент пары показывает, ведёт ли он это занятие сам."""

        teacher_name, schedule_entries = entries
        text = ScheduleFormatter._header(teacher_name, day_of_week, week_type)

        if not schedule_entries:
            return text + NO_LESSONS_TEXT

        for e, is_teacher_entry in schedule_entries:
            header, subject = _lesson_header(e)
            if is_teacher_entry:
                text += f"{header}📖 {subject}\n👫 {e.group}\n{_subgroup_line(e, '🧍🏼')}🏠 {e.room}\n\n"
            else:
                text += f"{header}📖 {subject}\n👨‍🏫 {e.teacher}\n🏠 {e.room}\n\n"

        return text

    @staticmethod
    def room(*, day_of_week: int, week_type: WeekType, entries: tuple[str, list[ScheduleEntry]]) -> str:
        room_name, schedule_entries = entries
        text = ScheduleFormatter._header(room_name, day_of_week, week_type)

        if not schedule_entries:
            return text + NO_LESSONS_TEXT

        for e in schedule_entries:
            # Для составной аудитории показываем, в какой её части проходит пара.
            room_mark = f"|{e.room[-2]}|" if e.room and e.room != room_name else " "
            header, subject = _lesson_header(e, room_mark)
            text += f"{header}📖 {subject}\n👫 {e.group}\n{_subgroup_line(e, '🧍🏼')}👨‍🏫 {e.teacher}\n\n"

        return text
