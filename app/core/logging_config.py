import logging
import sys
from datetime import datetime
from typing import Any

import structlog
from structlog.typing import EventDict

from app.core import log_buffer
from app.core.constants import TZ


def add_timestamp(_logger: Any, _method_name: str, event_dict: EventDict) -> EventDict:
    """Добавляет к записи время в часовом поясе из конфига."""

    event_dict["timestamp"] = datetime.now(TZ).isoformat()
    return event_dict


def setup_logging(service: str | None = None) -> None:
    """JSON-логи в stdout. С именем сервиса записи ещё и копятся для отправки в базу (см. app/core/log_buffer.py)."""

    shared_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        add_timestamp,
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared_processors,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.JSONRenderer(
                ensure_ascii=False,
            ),
        ],
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(logging.INFO)
    # uvicorn при запуске вешает на свои логгеры обработчики с обычным текстом — пусть пишут через корневой в JSON.
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logging.getLogger(name).handlers.clear()
        logging.getLogger(name).propagate = True
    if service is not None:
        log_buffer.install(service, formatter)

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            add_timestamp,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
