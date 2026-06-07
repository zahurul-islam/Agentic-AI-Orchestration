# OrchestraKit · Chapter 8 — LangGraph Deep Dive
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Point the chapter's tests at EITHER your work-in-progress (`starter/`) or the reference
`solution/`. Default is `solution/` — the published reference the book's listings are injected from, so a
bare `pytest` is green. Set `ORK_TARGET=starter` to point the tests at your own work-in-progress
and get the red → green exercise loop.

    pytest ch08-langgraph-deep-dive/tests                 # the reference solution (default, green)
    ORK_TARGET=starter  pytest ch08-langgraph-deep-dive/tests   # YOUR starter as you fill it in (red → green)
"""

import os
import sys
from pathlib import Path

_target = os.environ.get("ORK_TARGET", "solution")
_impl_dir = Path(__file__).parent / _target
if str(_impl_dir) not in sys.path:
    sys.path.insert(0, str(_impl_dir))
