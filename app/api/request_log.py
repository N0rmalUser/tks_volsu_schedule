import time
from collections.abc import Awaitable, Callable

import structlog
from fastapi import Request, Response
from structlog.contextvars import bind_contextvars, clear_contextvars

from app.api import auth


log = structlog.get_logger()

API_PREFIX = "/api/"
QUIET_PREFIXES = ("/api/v1/telemetry/",)


def _client(request: Request) -> str:
    service = request.headers.get("x-service")
    if service:
        return service[:20]
    if request.url.path.startswith("/api/v1/auth/") or auth.is_admin(request):
        return "panel"
    return "external"


def _bind_user(request: Request) -> None:
    """Пользователь бота, по действию которого бот пришёл в API (заголовок X-Platform-User: vk:123)."""

    platform, _, user_id = request.headers.get("x-platform-user", "").partition(":")
    if platform and user_id.isdigit():
        bind_contextvars(platform=platform[:10], user_id=int(user_id))


async def request_log(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    path = request.url.path
    if not path.startswith(API_PREFIX):
        return await call_next(request)

    clear_contextvars()
    bind_contextvars(client=_client(request))
    _bind_user(request)

    started = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        if not path.startswith(QUIET_PREFIXES):
            route = request.scope.get("route")
            (log.error if status >= 500 else log.info)(
                "http.request",
                method=request.method,
                route=getattr(route, "path", path),
                status=status,
                duration_ms=round((time.perf_counter() - started) * 1000, 1),
            )
        clear_contextvars()
