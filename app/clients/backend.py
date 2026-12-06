import asyncio
import time
from typing import Any
from urllib.parse import quote

import structlog
from aiohttp import ClientError, ClientSession, ClientTimeout
from pydantic import BaseModel
from structlog.contextvars import get_contextvars

from app.core import config
from app.core.enums import Platform, WeekType
from app.schemas.api import DaySchedule, Directory, ImportResult, TeacherDaySchedule, UploadedFile, UserOut, UserPatch
from app.schemas.telemetry import ClientService, HeartbeatIn, LogBatch, TelemetryAck


log = structlog.get_logger()

IMPORT_TIMEOUT = ClientTimeout(total=300)


class BackendError(Exception):
    """Бэкенд ответил ошибкой на корректный по форме запрос (4xx)."""

    def __init__(self, status: int, detail: Any) -> None:
        super().__init__(f"{status}: {detail}")
        self.status = status
        self.detail = detail


class BackendUnavailableError(Exception):
    """Бэкенд недоступен: сеть, таймаут или 5xx."""


class BackendClient:
    def __init__(
        self,
        base_url: str,
        token: str | None = None,
        *,
        service: ClientService,
        timeout: ClientTimeout | None = None,
        directory_ttl: float = 300,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self.service = service
        # Бэкенд пишет X-Service в логи запросов.
        self._headers = {"X-Service": service}
        if token:
            self._headers["Authorization"] = f"Bearer {token}"
        self._timeout = timeout or ClientTimeout(total=5)
        self._session: ClientSession | None = None

        self._directory: Directory | None = None
        self._directory_expires = 0.0
        self._directory_ttl = directory_ttl
        self._directory_lock = asyncio.Lock()

    def _get_session(self) -> ClientSession:
        # Сессия создаётся лениво, внутри работающего event loop.
        if self._session is None or self._session.closed:
            self._session = ClientSession(headers=self._headers, timeout=self._timeout)
        return self._session

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()

    async def _request[T: BaseModel](  # noqa: PLR0913
        self,
        method: str,
        path: str,
        model: type[T],
        *,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
        data: bytes | None = None,
        request_timeout: ClientTimeout | None = None,
    ) -> T:
        params = {key: str(value) for key, value in (params or {}).items() if value is not None}
        url = f"{self._base_url}/api/v1{path}"
        request_kwargs: dict[str, Any] = {"params": params, "json": json, "data": data, "headers": _user_header()}
        if request_timeout is not None:
            request_kwargs["timeout"] = request_timeout

        try:
            async with self._get_session().request(method, url, **request_kwargs) as response:
                if response.status >= 500:
                    raise BackendUnavailableError(f"{method} {path}: {response.status}")
                if response.status >= 400:
                    body = await response.json(content_type=None)
                    raise BackendError(response.status, body.get("detail") if isinstance(body, dict) else body)
                return model.model_validate(await response.json())
        except (ClientError, TimeoutError) as e:
            raise BackendUnavailableError(f"{method} {path}: {e!r}") from e

    async def send_logs(self, records: list[dict[str, Any]]) -> TelemetryAck:
        batch = LogBatch.model_validate({"service": self.service, "records": records})
        return await self._request("POST", "/telemetry/logs", TelemetryAck, json=batch.model_dump(mode="json"))

    async def heartbeat(self) -> TelemetryAck:
        body = HeartbeatIn(service=self.service).model_dump(mode="json")
        return await self._request("POST", "/telemetry/heartbeat", TelemetryAck, json=body)

    async def directory(self) -> Directory:
        """Справочник кэшируется: он меняется только вместе с конфигом бэкенда."""

        if self._directory is not None and time.monotonic() < self._directory_expires:
            return self._directory

        async with self._directory_lock:
            if self._directory is None or time.monotonic() >= self._directory_expires:
                try:
                    self._directory = await self._request("GET", "/directory", Directory)
                    self._directory_expires = time.monotonic() + self._directory_ttl
                except BackendUnavailableError:
                    # Устаревший справочник лучше, чем никакого.
                    if self._directory is None:
                        raise
                    log.warning("backend.directory_stale")

        return self._directory

    async def group_schedule(
        self,
        group_id: int,
        *,
        day_of_week: int | None = None,
        week_type: WeekType | None = None,
        subgroup: int | None = None,
    ) -> DaySchedule:
        params = {"day_of_week": day_of_week, "week_type": week_type, "subgroup": subgroup}
        return await self._request("GET", f"/schedule/groups/{group_id}", DaySchedule, params=params)

    async def teacher_schedule(
        self,
        teacher_id: int,
        *,
        day_of_week: int | None = None,
        week_type: WeekType | None = None,
    ) -> TeacherDaySchedule:
        params = {"day_of_week": day_of_week, "week_type": week_type}
        return await self._request("GET", f"/schedule/teachers/{teacher_id}", TeacherDaySchedule, params=params)

    async def room_schedule(
        self,
        room_id: int,
        *,
        day_of_week: int | None = None,
        week_type: WeekType | None = None,
    ) -> DaySchedule:
        params = {"day_of_week": day_of_week, "week_type": week_type}
        return await self._request("GET", f"/schedule/rooms/{room_id}", DaySchedule, params=params)

    async def ensure_user(self, platform: Platform, platform_user_id: int) -> UserOut:
        return await self._request("PUT", f"/users/{platform}/{platform_user_id}", UserOut)

    async def update_user(self, platform: Platform, platform_user_id: int, **fields: Any) -> UserOut:
        """Передавайте только то, что меняется: None в default_* сбрасывает выбор по умолчанию."""

        patch = UserPatch(**fields).model_dump(mode="json", exclude_unset=True)
        return await self._request("PATCH", f"/users/{platform}/{platform_user_id}", UserOut, json=patch)

    async def user_by_tg_topic(self, topic_id: int) -> UserOut | None:
        """Пользователь, которому принадлежит топик админского чата, или None."""

        try:
            return await self._request("GET", f"/users/by-tg-topic/{topic_id}", UserOut)
        except BackendError as e:
            if e.status == 404:
                return None
            raise

    async def import_college(self) -> ImportResult:
        return await self._request("POST", "/admin/imports/college", ImportResult, request_timeout=IMPORT_TIMEOUT)

    async def import_university(self) -> ImportResult:
        return await self._request("POST", "/admin/imports/university", ImportResult, request_timeout=IMPORT_TIMEOUT)

    async def upload_university_file(self, filename: str, content: bytes) -> UploadedFile:
        return await self._request(
            "PUT", f"/admin/university/files/{quote(filename, safe='')}", UploadedFile, data=content
        )


def _user_header() -> dict[str, str]:
    """Пользователь бота, чьё действие сейчас обрабатывается (его кладут в contextvars мидлвари логирования).

    Бэкенд привязывает к нему свои записи логов: так видно, что смотрел и где ошибся конкретный пользователь.
    """

    context = get_contextvars()
    platform, user_id = context.get("platform"), context.get("user_id")
    return {"X-Platform-User": f"{platform}:{user_id}"} if platform and user_id else {}


def create_backend_client(service: ClientService) -> BackendClient:
    """Клиент с адресом и токеном из конфига."""

    return BackendClient(
        config.api.backend_url,
        config.api.api_token.get_secret_value() if config.api.api_token else None,
        service=service,
    )
