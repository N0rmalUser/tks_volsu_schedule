FROM astral/uv:python3.14-bookworm-slim AS base

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"

COPY pyproject.toml uv.lock ./

FROM base AS common

RUN uv sync --frozen --no-dev --no-install-project --no-default-groups

COPY app/common ./app/common
COPY app/core ./app/core
COPY app/database ./app/database
COPY app/schemas ./app/schemas
COPY app/services ./app/services

FROM base AS migrations

RUN uv sync --frozen --no-dev --no-install-project --no-default-groups --group migrations

COPY app/core ./app/core
COPY app/database ./app/database
COPY app/schemas ./app/schemas

COPY alembic ./alembic
COPY alembic.ini ./

CMD ["alembic", "upgrade", "head"]

FROM common AS seed

COPY app/seed ./app/seed
# schedule.json может и не быть (справочники уже в базе): шаблон с примером гарантирует, что COPY не упадёт.
COPY schedule.example.json schedule*.json ./

CMD ["python", "-m", "app.seed"]

# Воркер, как и боты, не ходит в базу: по cron он вызывает импорт на бэкенде.
FROM base AS scheduler

RUN uv sync --frozen --no-dev --no-install-project --no-default-groups --group scheduler

COPY app/core ./app/core
COPY app/schemas ./app/schemas
COPY app/clients ./app/clients
COPY app/workers ./app/workers

CMD ["python", "-m", "app.workers.schedule_worker"]

FROM common AS backend

RUN uv sync --frozen --no-dev --no-install-project --no-default-groups --group backend

COPY app/api ./app/api

EXPOSE 8000

CMD ["uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]

# Боты не ходят в базу: в их образах нет app/database и app/services, всё нужное они берут у бэкенда.
FROM base AS telegram

RUN uv sync --frozen --no-dev --no-install-project --no-default-groups --group telegram

COPY app/core ./app/core
COPY app/schemas ./app/schemas
COPY app/clients ./app/clients
COPY app/common/schedule_formatter.py ./app/common/schedule_formatter.py
COPY app/tg ./app/tg

CMD ["python", "-m", "app.tg.bot"]

FROM base AS vk

RUN uv sync --frozen --no-dev --no-install-project --no-default-groups --group vk

COPY app/core ./app/core
COPY app/schemas ./app/schemas
COPY app/clients ./app/clients
COPY app/common/schedule_formatter.py ./app/common/schedule_formatter.py
COPY app/vk ./app/vk

CMD ["python", "-m", "app.vk.bot"]
