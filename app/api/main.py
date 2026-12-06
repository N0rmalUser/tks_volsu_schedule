from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import structlog
from fastapi import Depends, FastAPI
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from starlette.responses import Response
from starlette.types import Scope

from app.api import auth, security
from app.api.dependencies import SessionDep, require_admin
from app.api.request_log import request_log
from app.api.routers import admin, auth as auth_router, directory, schedule, telemetry as telemetry_router, users
from app.core import config
from app.core.logging_config import setup_logging
from app.database.session import engine
from app.services import schedule_config
from app.services.telemetry import Telemetry


log = structlog.get_logger()

PANEL_PATH = Path(__file__).resolve().parent / "panel"


class PanelFiles(StaticFiles):
    """Файлы админки. no-cache: браузер каждый раз сверяет ETag и после обновления бэкенда не держит старый JS."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    # Настройки проверяются при старте, а не при первом запросе, которому они понадобятся.
    for scope in ("database", "college", "api", "admin"):
        getattr(config, scope)
    await schedule_config.load()

    if config.api.api_token is None:
        log.warning("api.token_not_set", detail="API_TOKEN не задан, API открыт без токена")
    if not auth.is_enabled():
        log.warning("admin.disabled", detail="ADMIN_PASSWORD не задан, веб-админка отключена")

    log.info("backend.started")
    telemetry = Telemetry()
    telemetry.start()
    yield
    await telemetry.stop()
    await engine.dispose()


def create_app() -> FastAPI:
    # До первых сообщений uvicorn: он импортирует приложение раньше, чем пишет «Started server process».
    setup_logging("backend")
    app = FastAPI(
        title="Расписание кафедры ТКС ВолГУ",
        version="0.1.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    api_v1 = "/api/v1"
    app.include_router(directory.router, prefix=api_v1)
    app.include_router(schedule.router, prefix=api_v1)
    app.include_router(users.router, prefix=api_v1)
    app.include_router(admin.router, prefix=api_v1)
    app.include_router(auth_router.router, prefix=api_v1)
    app.include_router(telemetry_router.router, prefix=api_v1)
    app.middleware("http")(request_log)
    app.middleware("http")(security.security_middleware)

    app.mount("/admin", PanelFiles(directory=PANEL_PATH, html=True), name="admin")

    @app.get("/", include_in_schema=False)
    async def root() -> RedirectResponse:
        return RedirectResponse("/admin/")

    @app.get("/openapi.json", include_in_schema=False, dependencies=[Depends(require_admin)])
    async def openapi() -> JSONResponse:
        return JSONResponse(app.openapi())

    @app.get("/docs", include_in_schema=False, dependencies=[Depends(require_admin)])
    async def docs() -> HTMLResponse:
        return get_swagger_ui_html(openapi_url="/openapi.json", title=f"{app.title} — API")

    @app.get("/health", tags=["service"])
    async def health(session: SessionDep) -> dict[str, str]:
        """Проверка для healthcheck: сервис жив и достаёт до базы."""

        await session.execute(text("SELECT 1"))
        return {"status": "ok"}

    return app


app = create_app()
