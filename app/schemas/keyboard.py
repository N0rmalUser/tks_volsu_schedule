from dataclasses import dataclass, field


@dataclass(slots=True)
class KeyboardData:
    """Соответствие названий преподавателей, групп и аудиторий их id в базе данных."""

    teacher_ids: dict[str, int] = field(default_factory=dict)
    group_ids: dict[str, int] = field(default_factory=dict)
    room_ids: dict[str, int] = field(default_factory=dict)
