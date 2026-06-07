# OrchestraKit · Chapter 9 — CrewAI Deep Dive
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Point the chapter's tests at ``starter/`` (default) or the reference ``solution/``.

    pytest ch09-crewai-deep-dive/tests
    ORK_TARGET=starter  pytest ch09-crewai-deep-dive/tests
"""

import os
import sys
from pathlib import Path

_impl = Path(__file__).parent / os.environ.get("ORK_TARGET", "solution")
if str(_impl) not in sys.path:
    sys.path.insert(0, str(_impl))
