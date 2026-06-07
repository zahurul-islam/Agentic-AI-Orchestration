# OrchestraKit · Chapter 8 — LangGraph Deep Dive
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""`graph-demo` — run the Research-to-Report flow as a graph, on REAL LangGraph by default.

By default this drives **real LangGraph** (the `[langgraph]` extra): the identical plan → research →
synthesize flow expressed with LangGraph's `StateGraph`. If LangGraph isn't installed it falls back
to OrchestraKit's from-scratch `StateGraph` engine — which re-implements the same model and is what
the offline test suite exercises. Force either with `--engine langgraph|native_graph`.

    pip install "orchestrakit[langgraph]"     # to run on the real library
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from orchestrakit.engines import get_engine


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="graph-demo")
    parser.add_argument("topic", nargs="*")
    parser.add_argument(
        "--engine",
        default=None,
        help="force an engine: langgraph (real) | native_graph (from scratch)",
    )
    args = parser.parse_args(list(sys.argv[1:] if argv is None else argv))
    topic = " ".join(args.topic) or "the economics of fusion power"

    if args.engine:
        try:
            outcome = get_engine(args.engine).run(topic)
        except ValueError as e:
            print(e)
            return 1
        except ImportError:
            print(
                f"engine {args.engine!r} needs an extra: "
                f"pip install 'orchestrakit[{args.engine}]'"
            )
            return 1
    else:
        # Prefer the REAL LangGraph; fall back to the from-scratch StateGraph offline.
        try:
            outcome = get_engine("langgraph").run(topic)
            print("Engine: REAL LangGraph (langgraph.StateGraph)\n")
        except ImportError:
            print(
                "LangGraph not installed (pip install 'orchestrakit[langgraph]') — "
                "using OrchestraKit's from-scratch StateGraph.\n"
            )
            outcome = get_engine("native_graph").run(topic)

    print(f"engine: {outcome.engine}")
    print(f"topic : {outcome.topic}")
    print(f"nodes : plan -> research -> synthesize (revisions={outcome.revisions})")
    print(f"sections ({len(outcome.sections)}):")
    for role, _ in outcome.sections:
        print(f"  - {role}")
    print(f"tokens: {outcome.tokens}")
    print("\n--- report (first lines) ---")
    print("\n".join(outcome.report.splitlines()[:5]))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
