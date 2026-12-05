from collections.abc import Collection, Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.base import Base


class BaseRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_names[T: Base](self, model: type[T], names: Collection[str]) -> list[T]:
        if not names:
            return []

        result = await self.session.scalars(select(model).where(model.name.in_(names)))

        return list(result.all())

    async def add_many(self, entities: Sequence[Base]) -> None:
        if not entities:
            return
        self.session.add_all(entities)
