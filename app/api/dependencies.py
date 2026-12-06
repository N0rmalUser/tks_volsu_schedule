import secrets
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, HTTPException, Query, Request, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import auth
from app.common.utils import get_today
from app.core import config
from app.core.enums import WeekType
from app.database.session import session_scope
from app.services.schedule import ScheduleService


bearer = HTTPBearer(auto_error=False, description="Сервисный токен ботов и воркера (API_TOKEN)")


def require_client(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Security(bearer)],
) -> None:
    """Пускает ботов и воркер с сервисным токеном и админа, вошедшего в веб-админку.

    Пока API_TOKEN не задан, проверка токена отключена.
    """

    token = config.api.api_token
    if auth.is_admin(request) or token is None:
        return

    if credentials is None or not secrets.compare_digest(
        credentials.credentials.encode(), token.get_secret_value().encode()
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Нужен сервисный токен или вход в админку",
            headers={"WWW-Authenticate": "Bearer"},
        )


def require_admin(request: Request) -> None:
    """Только админ, вошедший в веб-админку."""

    if not auth.is_admin(request):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Нужен вход в админку")


async def get_session() -> AsyncIterator[AsyncSession]:
    """Одна сессия на запрос: коммит при успехе, откат при исключении."""

    async with session_scope() as session:
        yield session


def get_schedule_service() -> ScheduleService:
    return ScheduleService()


class DayQuery:
    """День и тип недели из query-параметров. Что не передано, берётся из сегодняшнего дня."""

    def __init__(
        self,
        day_of_week: Annotated[int | None, Query(ge=1, le=6, description="1 — понедельник, 6 — суббота")] = None,
        week_type: Annotated[WeekType | None, Query(description="odd — числитель, even — знаменатель")] = None,
    ) -> None:
        today_day, today_week = get_today()
        self.day_of_week = day_of_week or today_day
        self.week_type = week_type or today_week


SessionDep = Annotated[AsyncSession, Depends(get_session)]
ScheduleServiceDep = Annotated[ScheduleService, Depends(get_schedule_service)]
DayDep = Annotated[DayQuery, Depends()]
