# OrchestraKit · Chapter 10 — AutoGen Deep Dive
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""`autogen-demo` — run the research flow on REAL AutoGen when available, else the from-scratch model.

If the `autogen` library (AutoGen / AG2) is installed AND a local Gemma 4 server is reachable, this
drives the genuine AutoGen `GroupChat` + `GroupChatManager` (free, local model — no API key). If
either is missing it falls back to OrchestraKit's from-scratch `conversation` engine, which
re-implements AutoGen's turn-taking model, so the demo always runs offline. Either way it then shows
the same topic flowing through every offline engine — proving the engines are interchangeable.

    pip install "orchestrakit[autogen]"   # the real library
    ollama pull gemma4 && ollama serve    # the free local model
"""

from __future__ import annotations

import sys
from collections.abc import Sequence

from orchestrakit.core.providers.gemma import _ollama_reachable
from orchestrakit.engines import get_engine, offline_engines


def _real_autogen_available() -> bool:
    try:
        import autogen  # noqa: F401
    except ImportError:
        return False
    return _ollama_reachable("http://localhost:11434/v1")


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    topic = " ".join(args) or "the economics of fusion power"

    if _real_autogen_available():
        print("Engine: REAL AutoGen (autogen GroupChat + GroupChatManager) on local Gemma 4\n")
        outcome = get_engine("autogen").run(topic)
        print(
            f"AutoGen produced {len(outcome.sections)} researcher turn(s); "
            f"report_chars={len(outcome.report)}"
        )
        for name, content in outcome.sections[:3]:
            print(f"  {name:>11}: {content.splitlines()[0][:70]}")
    else:
        print("Engine: from-scratch `conversation` model (AutoGen's model, re-implemented).")
        print(
            "       (install `orchestrakit[autogen]` + run `ollama serve` with gemma4 to drive the"
        )
        print("        REAL AutoGen library here.)\n")
        outcome = get_engine("conversation").run(topic)
        print(
            f"Conversation produced {len(outcome.sections)} turn(s); "
            f"report_chars={len(outcome.report)}"
        )
        for name, content in outcome.sections[:3]:
            print(f"  {name:>11}: {content.splitlines()[0][:70]}")

    # Same topic, every offline engine -> identical ResearchEngine interface.
    print("\nInterchangeable engines (same ResearchEngine.run):")
    print("-" * 52)
    for name in offline_engines():
        out = get_engine(name).run(topic)
        print(f"  {name:<14} sections={len(out.sections)}  report_chars={len(out.report)}")
    print("\nSwap any engine by name — the rest of the app never changes.")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
