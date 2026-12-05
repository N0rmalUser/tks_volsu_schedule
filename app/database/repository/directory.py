from collections.abc import Collection, Sequence

from sqlalchemy import select

from app.database.models.schedule import Group, Room, Subject, Teacher
from app.database.repository.base import BaseRepository


class DirectoryRepository(BaseRepository):
    """Репозиторий для справочников: группы, преподаватели, предметы, аудитории."""

    async def get_groups(self, names: Collection[str]) -> list[Group]:
        return await self.get_by_names(Group, names)

    async def get_teachers(self, names: Collection[str]) -> list[Teacher]:
        return await self.get_by_names(Teacher, names)

    async def get_subjects(self, names: Collection[str]) -> list[Subject]:
        return await self.get_by_names(Subject, names)

    async def get_rooms(self, names: Collection[str]) -> list[Room]:
        return await self.get_by_names(Room, names)

    async def add_groups(self, groups: Sequence[Group]) -> None:
        await self.add_many(groups)

    async def add_teachers(self, teachers: Sequence[Teacher]) -> None:
        await self.add_many(teachers)

    async def add_subjects(self, subjects: Sequence[Subject]) -> None:
        await self.add_many(subjects)

    async def add_rooms(self, rooms: Sequence[Room]) -> None:
        await self.add_many(rooms)

    async def get_group_by_id(self, group_id: int) -> Group | None:
        return await self.session.get(Group, group_id)

    async def get_teacher_by_id(self, teacher_id: int) -> Teacher | None:
        return await self.session.get(Teacher, teacher_id)

    async def get_room_by_id(self, room_id: int) -> Room | None:
        return await self.session.get(Room, room_id)

    async def get_teacher_by_name(self, teacher_name: str) -> Teacher | None:
        result = await self.session.scalars(select(Teacher).where(Teacher.name == teacher_name))
        return result.first()
