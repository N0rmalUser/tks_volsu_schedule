from datetime import date, datetime, time

from pydantic import BaseModel, Field

from app.core.constants import LESSON_BY_NUMBER
from app.core.enums import GroupType, Platform, UserRole, WeekType
from app.schemas.schedule import ScheduleEntry


class DirectoryItem(BaseModel):
    id: int
    name: str


class TeacherItem(DirectoryItem):
    is_teacher: bool = Field(
        description="False — сотрудник кафедры, который только учится (есть в STUDENTS, но не в TEACHERS).",
    )


class Directory(BaseModel):
    """Списки, из которых пользователь выбирает, чьё расписание смотреть. Порядок как в справочниках."""

    groups: list[DirectoryItem]
    teachers: list[TeacherItem]
    rooms: list[DirectoryItem]
    group_layout: list[int | None] = Field(
        description=(
            "id групп в порядке из справочников с разделителями (null на месте «-»). "
            "Для клиентов, которые раскладывают группы сеткой, как Telegram."
        ),
    )


class Today(BaseModel):
    """День, расписание которого показывается «на сегодня». Воскресенье заменяется следующим понедельником."""

    date: date
    day_of_week: int = Field(ge=1, le=6)
    week_type: WeekType


class Lesson(BaseModel):
    number: int | None
    start: time | None
    end: time | None
    week_type: WeekType
    subject: str | None
    teacher: str | None
    room: str | None
    group: str | None = Field(description="Для потоковых пар — несколько групп через запятую.")
    subgroup: int | None

    @classmethod
    def from_entry(cls, entry: ScheduleEntry, **extra: object) -> Lesson:
        lesson_time = LESSON_BY_NUMBER.get(entry.lesson_number) if entry.lesson_number else None
        return cls(
            number=entry.lesson_number,
            start=lesson_time.start if lesson_time else None,
            end=lesson_time.end if lesson_time else None,
            week_type=entry.week_type,
            subject=entry.subject,
            teacher=entry.teacher,
            room=entry.room,
            group=entry.group,
            subgroup=entry.subgroup,
            **extra,
        )

    def to_entry(self, day_of_week: int) -> ScheduleEntry:
        """Обратное преобразование для клиентов, которые форматируют расписание через ScheduleFormatter."""

        return ScheduleEntry(
            lesson_number=self.number,
            day_of_week=day_of_week,
            week_type=self.week_type,
            subject=self.subject,
            teacher=self.teacher,
            room=self.room,
            group=self.group,
            subgroup=self.subgroup,
        )


class TeacherLesson(Lesson):
    is_own: bool = Field(
        description="False — пара группы, в которой преподаватель учится сам (сотрудник-студент).",
    )


class DaySchedule(BaseModel):
    target: DirectoryItem
    day_of_week: int = Field(ge=1, le=6)
    week_type: WeekType
    lessons: list[Lesson]


class TeacherDaySchedule(DaySchedule):
    lessons: list[TeacherLesson]


class UserOut(BaseModel):
    id: int
    platform: Platform
    platform_user_id: int
    role: UserRole
    group: DirectoryItem | None = Field(description="Последняя просмотренная группа.")
    teacher: DirectoryItem | None = Field(description="Последний просмотренный преподаватель.")
    default_group: DirectoryItem | None
    default_teacher: DirectoryItem | None
    default_id: int | None = Field(
        description=(
            "Чьё расписание показывать по кнопке «Расписание на сегодня»: для преподавателя — id преподавателя, "
            "иначе — id группы. Выбор по умолчанию, а если его нет — последний просмотренный."
        ),
    )
    created_at: datetime
    last_seen_at: datetime | None = Field(description="Последнее сообщение или нажатие кнопки в боте.")
    bot_blocked: bool
    tg_topic_id: int | None = Field(description="Топик пользователя в админском чате Telegram.")
    tg_tracking: bool = Field(description="Пересылать ли действия пользователя в его топик.")


class UserPatch(BaseModel):
    """Меняются только переданные поля. null в default_* сбрасывает выбор по умолчанию."""

    role: UserRole | None = None
    group_id: int | None = None
    teacher_id: int | None = None
    default_group_id: int | None = None
    default_teacher_id: int | None = None
    bot_blocked: bool | None = None
    tg_topic_id: int | None = None
    tg_tracking: bool | None = None


NOT_NULLABLE_USER_FIELDS = frozenset({"role", "bot_blocked", "tg_tracking"})


class ImportResult(BaseModel):
    group_type: GroupType
    rows: int = Field(description="Сколько пар загружено.")


class UploadedFile(BaseModel):
    name: str
    size: int


class UniversityFile(UploadedFile):
    modified: datetime


class UserPage(BaseModel):
    total: int
    items: list[UserOut]


class Stats(BaseModel):
    users_by_platform: dict[Platform, int]
    users_by_role: dict[UserRole, int]
    teachers_by_platform: dict[Platform, int]
    users_blocked: int
    lessons_by_type: dict[GroupType, int]


class PanelLinks(BaseModel):
    """Шаблоны ссылок для админки. null — не задан ADMIN_CHAT_ID или VK_GROUP_ID."""

    telegram_topic: str | None = Field(description="Подставьте {topic_id}.")
    vk_dialog: str | None = Field(description="Подставьте {user_id}.")


class LoginIn(BaseModel):
    password: str = Field(max_length=256)


class AuthStatus(BaseModel):
    enabled: bool = Field(description="False — ADMIN_PASSWORD не задан и админка отключена.")
    authenticated: bool
