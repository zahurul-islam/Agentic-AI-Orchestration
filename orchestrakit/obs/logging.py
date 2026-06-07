# OrchestraKit · Chapter 14 — Production Foundations
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Structured logging for the framework.

Library logging hygiene: OrchestraKit attaches a ``NullHandler`` to its root logger and emits
nothing by default, so importing the package never spams an application's output (the standard
library's recommended practice for libraries). An application — or the test suite — opts in by
calling :func:`configure_logging`, which installs a handler with either a human-readable or a
JSON-lines formatter suitable for log aggregation.

    from orchestrakit.obs.logging import get_logger, configure_logging

    configure_logging(level="INFO", json=True)        # once, at app startup
    log = get_logger("runtime.jobs")                  # logger name "orchestrakit.runtime.jobs"
    log.info("job started", extra={"job_id": "abc", "tool": "search"})
"""

from __future__ import annotations

import json
import logging
from typing import Any

ROOT = "orchestrakit"

# Reserved LogRecord attributes — anything else on the record is treated as structured context.
_RESERVED = frozenset(logging.makeLogRecord({}).__dict__) | {"message", "asctime", "taskName"}


def get_logger(name: str | None = None) -> logging.Logger:
    """Return a namespaced logger, e.g. ``get_logger("runtime.jobs")`` → ``orchestrakit.runtime.jobs``.

    Modules use this instead of ``logging.getLogger(__name__)`` so every framework log line shares
    the ``orchestrakit`` prefix and can be filtered or routed as one tree."""
    return logging.getLogger(ROOT if not name else f"{ROOT}.{name}")


class JsonFormatter(logging.Formatter):
    """Render each record as one JSON object (one line) — ready for ingestion by a log pipeline.

    Any non-standard fields passed via ``logger.info(..., extra={...})`` are merged into the object,
    so structured context (job id, tool name, token cost) is queryable rather than buried in a string.
    """

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key not in _RESERVED and not key.startswith("_"):
                payload[key] = value
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(*, level: int | str = "INFO", json: bool = False) -> logging.Logger:
    """Install a single handler on the ``orchestrakit`` root logger and set its level.

    Idempotent: replaces any handler a previous call installed, so it is safe to call from tests.
    Pass ``json=True`` for one-JSON-object-per-line output; otherwise a concise human format."""
    logger = logging.getLogger(ROOT)
    logger.setLevel(level)
    # drop handlers a prior configure_logging() added, but keep the NullHandler safety net
    logger.handlers = [h for h in logger.handlers if isinstance(h, logging.NullHandler)]
    handler = logging.StreamHandler()
    handler.setFormatter(
        JsonFormatter()
        if json
        else logging.Formatter("%(asctime)s %(levelname)-7s %(name)s — %(message)s", "%H:%M:%S")
    )
    handler.set_name("orchestrakit-configured")
    logger.addHandler(handler)
    logger.propagate = False
    return logger


# Library default: emit nothing until an application configures logging.
get_logger().addHandler(logging.NullHandler())
