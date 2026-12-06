from pydantic import BaseModel, Field, field_validator


GROUP_SEPARATOR = "-"


class SubstituteRule(BaseModel):
    teacher: str = Field(description="Кто на самом деле ведёт пару.")
    subject_contains: str | None = Field(
        default=None,
        description="Правило срабатывает, если название предмета содержит эту строку. Пусто — для всех пар.",
    )


class ScheduleConfig(BaseModel):
    numerator: int = Field(ge=0, le=1, description="1 — неделя с 1 сентября числитель, 0 — знаменатель.")

    groups: list[str] = Field(
        description=f"Порядок групп в клавиатуре; «{GROUP_SEPARATOR}» — разрыв строки в Telegram."
    )
    teachers: list[str]
    rooms: list[str]
    parent_rooms: dict[str, list[str]] = Field(
        default={},
        description="Аудитория → аудитории, чьё расписание показывается вместе с ней.",
    )

    students: dict[str, str] = Field(
        default={},
        description="Сотрудник кафедры, который учится → его группа (можно с подгруппой: «РСК-241.1»).",
    )
    aliases: dict[str, str] = Field(default={}, description="Правильное ФИО → как оно написано в расписании с ошибкой.")
    substitute: dict[str, list[str]] = Field(
        default={},
        description="Преподаватель → чьи пары тоже показывать в его расписании.",
    )

    college_teachers: list[str] = Field(
        default=[], description="Преподаватели, чьё расписание берётся из API колледжа."
    )
    substitute_college: dict[str, list[SubstituteRule]] = Field(
        default={},
        description="Преподаватель колледжа → кто на самом деле ведёт его пары.",
    )

    @field_validator("groups", "teachers", "rooms", "college_teachers", mode="after")
    @classmethod
    def _clean_names(cls, value: list[str]) -> list[str]:
        """Убирает пробелы по краям, пустые строки и повторы (разделители групп остаются)."""

        result: list[str] = []
        for name in (item.strip() for item in value):
            if name and (name == GROUP_SEPARATOR or name not in result):
                result.append(name)
        return result

    @property
    def all_personal(self) -> list[str]:
        """Объединённый список преподавателей и сотрудников-студентов."""

        return sorted(set(self.teachers) | set(self.students))
