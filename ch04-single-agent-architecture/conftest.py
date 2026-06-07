# OrchestraKit · Chapter 4 — Single-Agent Architecture
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Point the chapter's tests at EITHER the reference ``solution/`` (default) or your ``starter/``.

    pytest ch04-single-agent-architecture/tests                       # the reference solution (default, green)
    ORK_TARGET=starter  pytest ch04-single-agent-architecture/tests   # tests YOUR starter — red until the 3 TODOs are done
"""

import os
import sys
from pathlib import Path

_impl = Path(__file__).parent / os.environ.get("ORK_TARGET", "solution")
if str(_impl) not in sys.path:
    sys.path.insert(0, str(_impl))
