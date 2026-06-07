# OrchestraKit · Chapter 9 — CrewAI Deep Dive
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""`crew-demo` — run the research flow as a CrewAI-style crew, and compare engines.

Offline by default it uses the from-scratch `crew` engine. It also prints a side-by-side comparison
of the available engines: adapter lines-of-code (how concise each is to express) and wall-clock
latency on the same offline topic — the Chapter 8 vs Chapter 9 comparison the chapter promises.
"""

from __future__ import annotations

import sys
import time
from collections.abc import Sequence
from pathlib import Path

from orchestrakit.engines import get_engine

_ENGINE_FILES = {
    "native_graph": "orchestrakit/engines/native_graph.py",
    "langgraph": "orchestrakit/engines/langgraph_engine.py",
    "crew": "orchestrakit/engines/crew_engine.py",
    "crewai": "orchestrakit/engines/crewai_engine.py",
}
_REPO_ROOT = Path(__file__).resolve().parents[2]


def _code_loc(path: str) -> int:
    """Count non-blank, non-comment, non-docstring-ish lines of an adapter file."""
    lines = (_REPO_ROOT / path).read_text().splitlines()
    count, in_doc = 0, False
    for raw in lines:
        s = raw.strip()
        if s.startswith('"""') and s.count('"""') == 1:
            in_doc = not in_doc
            continue
        if in_doc or not s or s.startswith("#"):
            continue
        count += 1
    return count


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    topic = " ".join(args) or "the economics of fusion power"

    # Prefer the REAL CrewAI; fall back to the from-scratch crew model offline.
    try:
        outcome = get_engine("crewai").run(topic)
        print(f"engine: {outcome.engine}  (REAL CrewAI: Agents + Tasks + Crew)")
    except ImportError:
        print(
            "CrewAI not installed (pip install 'orchestrakit[crewai]', Python <=3.12) — "
            "using OrchestraKit's from-scratch crew model."
        )
        outcome = get_engine("crew").run(topic)
        print(f"engine: {outcome.engine}  (from-scratch CrewAI model)")
    print(f"topic : {outcome.topic}")
    print(f"crew  : {len(outcome.sections)} researchers + 1 writer (sequential task pipeline)")
    print("\n--- report (first lines) ---")
    print("\n".join(outcome.report.splitlines()[:4]))

    print("\nEngine comparison (offline, same topic)")
    print("-" * 58)
    print(f"{'engine':<14}{'adapter LOC':>13}{'latency (s)':>15}{'status':>14}")
    for name in ("native_graph", "crew", "langgraph", "crewai"):
        loc = _code_loc(_ENGINE_FILES[name])
        try:
            start = time.perf_counter()
            get_engine(name).run(topic)
            lat = f"{time.perf_counter() - start:.3f}"
            status = "ran"
        except ImportError:
            lat, status = "-", "needs extra"
        except Exception as e:
            lat, status = "-", type(e).__name__
        print(f"{name:<14}{loc:>13}{lat:>15}{status:>14}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
