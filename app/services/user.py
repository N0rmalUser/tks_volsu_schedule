from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import Platform, UserRole
from app.database.models import User
from app.database.repository.user import UserRepository


class UserService:
    def __init__(self, session: AsyncSession, user: User) -> None:
        self.session = session
        self.repo = UserRepository(session)
        self.user = user

    @classmethod
    async def create(cls, session: AsyncSession, platform: Platform, user_id: int) -> UserService:
        repo = UserRepository(session)
        user = await repo.get_or_create(platform=platform, platform_user_id=user_id)
        return cls(session, user)

    @classmethod
    async def from_tg_topic(
        cls,
        session: AsyncSession,
        tg_topic_id: int,
    ) -> UserService | None:
        repo = UserRepository(session)

        user = await repo.get_by_tg_topic_id(
            tg_topic_id=tg_topic_id,
        )

        if user is None:
            return None

        return cls(session, user)

    def get_default_id(self) -> int | None:
        if self.user.role == UserRole.TEACHER:
            entity = self.user.default_teacher or self.user.teacher
        else:
            entity = self.user.default_group or self.user.group

        return entity.id if entity else None
