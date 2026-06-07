# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Shared test setup for the whole learning track.

Makes the shared `orchestrakit` package importable even without `pip install -e .`, and puts the
Research-to-Report app on the path so the app-integration tests can `from server.app import ...`.
"""

from __future__ import annotations

import sys
from pathlib import Path

_LEARN = Path(__file__).resolve().parent
for _p in (_LEARN, _LEARN / "apps" / "research-report"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
