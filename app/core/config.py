"""Настройки приложения.

Переменные лежат в .env в корне проекта. Справочники расписания — не здесь: при первом запуске seed переносит их в базу
из schedule.json (см. app/services/schedule_config.py).

docker-compose.yml раздаёт каждому сервису только нужные ему переменные, поэтому настройки разбиты по областям и
создаются при первом обращении: `config.telegram` проверяет только переменные Telegram, и VK-боту не нужен
ни токен Telegram, ни пароль от базы.
"""

from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


ROOT_PATH = Path(__file__).resolve().parent.parent.parent


class _Settings(BaseSettings):
    # hide_input_in_errors: в ошибках валидации не печатаются значения переменных, среди которых есть токены.
    model_config = SettingsConfigDict(
        env_file=ROOT_PATH / ".env",
        extra="ignore",
        hide_input_in_errors=True,
    )


class CommonSettings(_Settings):
    """Все сервисы."""

    timezone: str = "Europe/Moscow"


class DatabaseSettings(_Settings):
    """migrations, seed, backend."""

    postgres_host: str = "postgres"
    postgres_port: int = 5432
    postgres_user: str = "postgres"
    postgres_password: SecretStr
    postgres_db: str = "postgres"

    @property
    def database_url(self) -> URL:
        return URL.create(
            drivername="postgresql+asyncpg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )

    @property
    def alembic_database_url(self) -> str:
        return self.database_url.render_as_string(hide_password=False)


class CollegeSettings(_Settings):
    """backend: доступ к API расписания колледжа."""

    api_url: str
    api_key: SecretStr


class ApiSettings(_Settings):
    """backend и его клиенты: боты и воркер."""

    backend_url: str = "http://backend:8000"
    # Если не задан, API открыт без токена.
    api_token: SecretStr | None = None

    @field_validator("api_token", mode="before")
    @classmethod
    def _empty_token_is_none(cls, value: object) -> object:
        return value or None


class AdminSettings(_Settings):
    """backend: веб-админка."""

    # Если не задан, админка отключена.
    admin_password: SecretStr | None = None
    # Смена секрета или пароля разлогинивает всех.
    admin_session_secret: SecretStr | None = None
    admin_session_hours: int = Field(default=12, ge=1, le=24 * 30)
    # Для ссылок на топик пользователя в админском чате Telegram и на диалог в сообществе VK.
    admin_chat_id: int | None = None
    vk_group_id: int | None = None
    # Итоги по дням для графиков за год хранятся всегда.
    log_retention_days: int = Field(default=30, ge=1)

    @field_validator("admin_password", "admin_session_secret", "admin_chat_id", "vk_group_id", mode="before")
    @classmethod
    def _empty_is_none(cls, value: object) -> object:
        return value or None


class TelegramSettings(_Settings):
    tg_bot_token: SecretStr
    admin_chat_id: int = Field(
        description=(
            "ID административного чата.\n"
            "Для каждого пользователя, нажавшего «Начать», "
            "бот создаёт отдельный топик.\n"
            "Сообщения из топика пересылаются пользователю."
        ),
    )


class VkSettings(_Settings):
    vk_bot_token: SecretStr


class WorkerSettings(_Settings):
    college_cron: str = "0 */3 * * *"


_FACTORIES: dict[str, type[_Settings]] = {
    "common": CommonSettings,
    "database": DatabaseSettings,
    "college": CollegeSettings,
    "api": ApiSettings,
    "admin": AdminSettings,
    "telegram": TelegramSettings,
    "vk": VkSettings,
    "worker": WorkerSettings,
}

# Для type checker'ов: сами объекты создаёт __getattr__ при первом обращении.
common: CommonSettings
database: DatabaseSettings
college: CollegeSettings
api: ApiSettings
admin: AdminSettings
telegram: TelegramSettings
vk: VkSettings
worker: WorkerSettings


def __getattr__(name: str) -> _Settings:
    factory = _FACTORIES.get(name)
    if factory is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    settings = factory()
    globals()[name] = settings
    return settings
