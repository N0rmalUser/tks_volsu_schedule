"""Вход в веб-админку: пароль из ADMIN_PASSWORD и подписанная cookie.

Cookie — это срок действия и HMAC от него. Ключ выводится из пароля и ADMIN_SESSION_SECRET через scrypt, чтобы по
украденной cookie нельзя было подобрать пароль перебором.
"""

import functools
import hashlib
import hmac
import time
from collections import deque

from fastapi import Request, Response

from app.core import config


COOKIE_NAME = "admin_session"


@functools.cache
def _derive_key(password: str, secret: str) -> bytes:
    return hashlib.scrypt(password.encode(), salt=b"admin-session:" + secret.encode(), n=2**14, r=8, p=1, dklen=32)


def _key() -> bytes | None:
    password = config.admin.admin_password
    if password is None:
        return None
    secret = config.admin.admin_session_secret
    return _derive_key(password.get_secret_value(), secret.get_secret_value() if secret else "")


def _sign(key: bytes, expires: str) -> str:
    return hmac.new(key, expires.encode(), hashlib.sha256).hexdigest()


def is_enabled() -> bool:
    return config.admin.admin_password is not None


def check_password(password: str) -> bool:
    expected = config.admin.admin_password
    return expected is not None and hmac.compare_digest(password.encode(), expected.get_secret_value().encode())


def session_ttl() -> int:
    return config.admin.admin_session_hours * 60 * 60


def is_admin(request: Request) -> bool:
    key = _key()
    value = request.cookies.get(COOKIE_NAME)
    if key is None or not value or "." not in value:
        return False

    expires, signature = value.split(".", 1)
    now = time.time()
    # Верхняя граница: после уменьшения ADMIN_SESSION_HOURS старые длинные сессии тоже перестают действовать.
    return (
        expires.isdigit()
        and now < int(expires) <= now + session_ttl()
        and hmac.compare_digest(signature, _sign(key, expires))
    )


def login(request: Request, response: Response) -> None:
    key = _key()
    if key is None:
        raise RuntimeError("ADMIN_PASSWORD не задан")

    ttl = session_ttl()
    expires = str(int(time.time()) + ttl)
    response.set_cookie(
        COOKIE_NAME,
        f"{expires}.{_sign(key, expires)}",
        max_age=ttl,
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https",
    )


def logout(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, httponly=True, samesite="strict")


class LoginLimiter:
    """Не больше attempts неудачных входов с одного IP за window секунд. Счётчики живут в памяти процесса."""

    def __init__(self, attempts: int = 10, window: int = 15 * 60, max_ips: int = 10_000) -> None:
        self.attempts = attempts
        self.window = window
        self.max_ips = max_ips
        self._failures: dict[str, deque[float]] = {}

    def _recent(self, ip: str, now: float) -> deque[float]:
        failures = self._failures.get(ip, deque())
        while failures and failures[0] <= now - self.window:
            failures.popleft()
        if not failures:
            self._failures.pop(ip, None)
        return failures

    def retry_after(self, ip: str) -> int | None:
        """Через сколько секунд можно пробовать снова, или None, если можно сейчас."""

        now = time.monotonic()
        failures = self._recent(ip, now)
        if len(failures) < self.attempts:
            return None
        return max(1, int(failures[0] + self.window - now) + 1)

    def fail(self, ip: str) -> None:
        now = time.monotonic()
        if ip not in self._failures and len(self._failures) >= self.max_ips:
            # Перебор с множества адресов: старые записи вытесняются, чтобы память не росла без предела.
            for stale in list(self._failures)[: self.max_ips // 10]:
                del self._failures[stale]
        failures = self._recent(ip, now)
        failures.append(now)
        self._failures[ip] = failures

    def reset(self, ip: str) -> None:
        self._failures.pop(ip, None)


login_limiter = LoginLimiter()
