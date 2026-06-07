# OrchestraKit — package unit tests: observability (structured logging, tracing)
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
from __future__ import annotations

import json
import logging

from orchestrakit.obs.logging import JsonFormatter, configure_logging, get_logger


def test_get_logger_is_namespaced_under_orchestrakit():
    assert get_logger("runtime.jobs").name == "orchestrakit.runtime.jobs"
    assert get_logger().name == "orchestrakit"


def test_library_is_silent_by_default_with_a_null_handler():
    root = logging.getLogger("orchestrakit")
    assert any(isinstance(h, logging.NullHandler) for h in root.handlers)


def test_json_formatter_emits_one_object_with_structured_context():
    record = logging.LogRecord(
        name="orchestrakit.runtime",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="job started",
        args=(),
        exc_info=None,
    )
    record.job_id = "abc"  # structured context via `extra=`
    record.tool = "search"
    obj = json.loads(JsonFormatter().format(record))
    assert obj["message"] == "job started"
    assert obj["level"] == "INFO"
    assert obj["job_id"] == "abc" and obj["tool"] == "search"


def test_configure_logging_is_idempotent_and_sets_level():
    configure_logging(level="DEBUG")
    configure_logging(level="WARNING", json=True)  # second call must not stack handlers
    root = logging.getLogger("orchestrakit")
    configured = [h for h in root.handlers if h.get_name() == "orchestrakit-configured"]
    assert len(configured) == 1
    assert root.level == logging.WARNING
    # restore library-default quiet state for other tests
    root.handlers = [h for h in root.handlers if isinstance(h, logging.NullHandler)]
    root.setLevel(logging.NOTSET)
