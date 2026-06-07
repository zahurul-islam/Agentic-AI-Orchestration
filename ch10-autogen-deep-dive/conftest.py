# OrchestraKit · Chapter 10 — AutoGen Deep Dive
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Point the chapter's tests at the reference ``solution/`` (default) or your ``starter/``.

    pytest ch10-autogen-deep-dive/tests                    # reference solution — green
    ORK_TARGET=starter  pytest ch10-autogen-deep-dive/tests  # YOUR starter — red until done
"""

import os
import sys
from pathlib import Path

_impl = Path(__file__).parent / os.environ.get("ORK_TARGET", "solution")
if str(_impl) not in sys.path:
    sys.path.insert(0, str(_impl))
