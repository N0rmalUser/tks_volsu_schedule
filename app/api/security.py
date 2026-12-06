from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse


SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})

PANEL_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; "
    "frame-ancestors 'none'"
)
DOCS_CSP = (
    "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' data: https://fastapi.tiangolo.com; "
    "connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
)
DOCS_PATHS = ("/docs", "/docs/oauth2-redirect")

STATIC_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
}


def _cross_site(request: Request) -> bool:
    """Браузер шлёт Origin у всех изменяющих запросов, боты его не шлют. SameSite=Strict не спасает от соседнего
    поддомена, проверка Origin — спасает."""

    if request.method in SAFE_METHODS:
        return False
    if request.headers.get("sec-fetch-site") in {"cross-site", "same-site"}:
        return True
    origin = request.headers.get("origin")
    return origin is not None and origin != f"{request.url.scheme}://{request.url.netloc}"


async def security_middleware(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    if _cross_site(request):
        response: Response = JSONResponse({"detail": "Запрос с чужого сайта отклонён"}, status_code=403)
    else:
        response = await call_next(request)

    headers = response.headers
    for name, value in STATIC_HEADERS.items():
        headers.setdefault(name, value)
    headers.setdefault("Content-Security-Policy", DOCS_CSP if request.url.path in DOCS_PATHS else PANEL_CSP)
    if request.url.path.startswith("/api/"):
        headers.setdefault("Cache-Control", "no-store")
    return response
