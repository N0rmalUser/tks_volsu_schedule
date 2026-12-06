import asyncio

import structlog
from fastapi import APIRouter, HTTPException, Request, Response, status

from app.api import auth
from app.schemas.api import AuthStatus, LoginIn


router = APIRouter(prefix="/auth", tags=["auth"])
log = structlog.get_logger()

# Неудачные попытки обрабатываются по одной: параллельные запросы не ускоряют перебор.
FAILED_LOGIN_DELAY = 1
_failed_login_lock = asyncio.Lock()


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.get("/me")
async def auth_status(request: Request) -> AuthStatus:
    return AuthStatus(enabled=auth.is_enabled(), authenticated=auth.is_admin(request))


@router.post("/login", status_code=status.HTTP_204_NO_CONTENT)
async def login(credentials: LoginIn, request: Request, response: Response) -> None:
    if not auth.is_enabled():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Админка отключена: задайте ADMIN_PASSWORD"
        )

    ip = _client_ip(request)
    retry_after = auth.login_limiter.retry_after(ip)
    if retry_after is not None:
        log.warning("admin.login_rate_limited", ip=ip)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Слишком много неудачных попыток. Попробуйте через {retry_after // 60 + 1} мин.",
            headers={"Retry-After": str(retry_after)},
        )

    if not auth.check_password(credentials.password):
        auth.login_limiter.fail(ip)
        log.warning("admin.login_failed", ip=ip)
        async with _failed_login_lock:
            await asyncio.sleep(FAILED_LOGIN_DELAY)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Неверный пароль")

    auth.login_limiter.reset(ip)
    auth.login(request, response)
    log.info("admin.login", ip=ip)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response) -> None:
    auth.logout(response)
