from typing import Any

from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert

from app.database.models import Setting
from app.database.repository.base import BaseRepository


class SettingRepository(BaseRepository):
    async def get(self, key: str) -> dict[str, Any] | None:
        setting = await self.session.get(Setting, key)
        return setting.value if setting else None

    async def set(self, key: str, value: dict[str, Any]) -> None:
        stmt = (
            insert(Setting)
            .values(key=key, value=value)
            .on_conflict_do_update(index_elements=[Setting.key], set_={"value": value, "updated_at": func.now()})
        )
        await self.session.execute(stmt)

    async def add_if_missing(self, key: str, value: dict[str, Any]) -> bool:
        """Сохраняет значение, только если ключа ещё нет. Возвращает True, если сохранило."""

        stmt = insert(Setting).values(key=key, value=value).on_conflict_do_nothing(index_elements=[Setting.key])
        result = await self.session.execute(stmt)
        return bool(result.rowcount)
