"""Configuracao de logging estruturado do companies-service."""

from __future__ import annotations

import json
import logging
import sys
from typing import Any

_CONFIGURADO = False


class FormatadorJson(logging.Formatter):
    """Formata os registros como JSON, com os campos `extra` no nivel superior."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for chave, valor in record.__dict__.items():
            if chave in _CAMPOS_PADRAO:
                continue
            payload[chave] = valor
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


_CAMPOS_PADRAO = frozenset(
    {
        "args",
        "asctime",
        "created",
        "exc_info",
        "exc_text",
        "filename",
        "funcName",
        "levelname",
        "levelno",
        "lineno",
        "message",
        "module",
        "msecs",
        "msg",
        "name",
        "pathname",
        "process",
        "processName",
        "relativeCreated",
        "stack_info",
        "taskName",
        "thread",
        "threadName",
    }
)


def configurar_logging(nivel: str = "INFO", formato_json: bool = False) -> None:
    """Configura o logging raiz do processo. Idempotente."""
    global _CONFIGURADO
    if _CONFIGURADO:
        return

    handler = logging.StreamHandler(sys.stdout)
    if formato_json:
        handler.setFormatter(FormatadorJson())
    else:
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)-8s %(name)s - %(message)s")
        )

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(nivel.upper())

    # Silencia o log ruidoso do SQLAlchemy (mantem WARNING e acima).
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)

    _CONFIGURADO = True
