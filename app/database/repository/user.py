from typing import Literal

from sqlalchemy import ColumnElement, String, cast, func, select
from sqlalchemy.orm import InstrumentedAttribute, joinedload

from app.core.enums import Platform, UserRole
from app.database.models import User
from app.database.repository.base import BaseRepository


UserSort = Literal["created_at", "last_seen_at", "platform_user_id"]

SORT_COLUMNS = {
    "created_at": User.created_at,
    "last_seen_at": User.last_seen_at,
    "platform_user_id": User.platform_user_id,
}


class UserRepository(BaseRepository):
    async def get(
        self,
        *,
        platform: Platform,
        platform_user_id: int,
    ) -> User | None:
        stmt = (
            select(User)
            .where(
                User.platform == platform,
                User.platform_user_id == platform_user_id,
            )
            .options(
                joinedload(User.group),
                joinedload(User.teacher),
                joinedload(User.default_group),
                joinedload(User.default_teacher),
            )
        )

        return await self.session.scalar(stmt)

    async def add(self, user: User) -> User:
        self.session.add(user)
        await self.session.flush()
        return user

    async def get_or_create(
        self,
        *,
        platform: Platform,
        platform_user_id: int,
    ) -> User:
        user = await self.get(
            platform=platform,
            platform_user_id=platform_user_id,
        )

        if user:
            return user

        return await self.add(
            User(
                platform=platform,
                platform_user_id=platform_user_id,
            )
        )

    async def search(  # noqa: PLR0913
        self,
        *,
        platform: Platform | None = None,
        role: UserRole | None = None,
        id_contains: str | None = None,
        bot_blocked: bool | None = None,
        sort: UserSort = "created_at",
        descending: bool = True,
        limit: int,
        offset: int,
    ) -> tuple[list[User], int]:
        """Страница пользователей и сколько всего подходит под фильтры.

        Кто ни разу не пользовался ботом (last_seen_at пуст), при сортировке по нему всегда в конце.
        """

        filters = []
        if platform is not None:
            filters.append(User.platform == platform)
        if role is not None:
            filters.append(User.role == role)
        if id_contains:
            filters.append(cast(User.platform_user_id, String).contains(id_contains, autoescape=True))
        if bot_blocked is not None:
            filters.append(User.bot_blocked == bot_blocked)

        total = await self.session.scalar(select(func.count()).select_from(User).where(*filters))
        stmt = (
            select(User)
            .where(*filters)
            .order_by(
                SORT_COLUMNS[sort].desc().nulls_last() if descending else SORT_COLUMNS[sort].asc().nulls_last(),
                User.id.desc() if descending else User.id.asc(),
            )
            .limit(limit)
            .offset(offset)
            .options(
                joinedload(User.group),
                joinedload(User.teacher),
                joinedload(User.default_group),
                joinedload(User.default_teacher),
            )
        )
        users = await self.session.scalars(stmt)
        return list(users.all()), total or 0

    async def count_by[T](self, column: InstrumentedAttribute[T], *where: ColumnElement[bool]) -> dict[T, int]:
        rows = await self.session.execute(select(column, func.count()).where(*where).group_by(column))
        return dict(rows.all())

    async def count_blocked(self) -> int:
        return await self.session.scalar(select(func.count()).select_from(User).where(User.bot_blocked)) or 0

    async def get_by_tg_topic_id(
        self,
        tg_topic_id: int,
    ) -> User | None:
        stmt = select(User).where(
            User.tg_topic_id == tg_topic_id,
        )

        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def update(
        self,
        *,
        user: User,
        **kwargs,
    ) -> None:
        for key, value in kwargs.items():
            if hasattr(user, key):
                setattr(user, key, value)
            else:
                raise ValueError(f"У модели User нет поля {key}")
