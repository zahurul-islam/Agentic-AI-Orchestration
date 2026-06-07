# OrchestraKit · ch02-llm-fundamentals-for-agents
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Point the chapter's tests at the reference ``solution/`` (default) or your ``starter/`` work (ORK_TARGET=starter).

The default is ``solution`` so a fresh checkout is green. To do the exercise red->green, run the tests
against your own implementation with ``ORK_TARGET=starter pytest tests`` — they stay red until you
complete the two TODOs in ``starter/llm_assistant.py``."""

import os
import sys
from pathlib import Path

_impl = Path(__file__).parent / os.environ.get("ORK_TARGET", "solution")
if str(_impl) not in sys.path:
    sys.path.insert(0, str(_impl))
