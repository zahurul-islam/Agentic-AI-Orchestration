# OrchestraKit · Chapter 15 — Security & Governance
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""`ship-demo` — the whole OrchestraKit stack, end to end, offline.

It exercises the full product through one run: a governed, traced research pipeline, then shows the
governance control plane (allow / approval / deny / kill switch) and prints the ship checklist.
This is the book's closing demonstration: everything built across 15 chapters, working together.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence

from orchestrakit.governance.governor import GovernedToolRegistry, build_default_governor
from orchestrakit.obs.tracing import Tracer
from orchestrakit.runtime.research import build_research_coordinator
from orchestrakit.tools import ToolRegistry, default_tools
from orchestrakit.tools.base import tool


@tool(name="shell", description="Run a shell command (SENSITIVE).")
def _shell(cmd: str) -> str:
    return f"(simulated) ran: {cmd}"


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    topic = " ".join(args) or "the economics of fusion power"

    print("OrchestraKit — full product, end to end (offline)")
    print("=" * 60)

    # 1) The research pipeline (Ch.6) under a trace (Ch.14).
    tracer = Tracer()
    coord = build_research_coordinator()
    with tracer.span("research", topic=topic):
        outcome = coord.run_sync(topic)
    print(
        f"[1] Research: {len(outcome.assignments)} agents in parallel -> report "
        f"({len(outcome.answer)} chars), {outcome.total_usage.total_tokens} tokens"
    )
    print("    trace: " + ", ".join(f"{s.name} {s.duration_ms:.1f}ms" for s in tracer.spans()))

    # 2) Governance (Ch.15): allow, require-approval, deny, kill switch.
    print("\n[2] Governance control plane:")
    auto_approve = build_default_governor(approver=lambda a: True)
    gov_tools = GovernedToolRegistry(ToolRegistry([*default_tools(), _shell]), auto_approve)
    print(f"    calculator (allowed) : {gov_tools.call('calculator', '24*7+3')}")
    print(f"    shell (auto-approved): {gov_tools.call('shell', 'echo hi')}")
    print(f"    rm -rf (denied)      : {gov_tools.call('shell', 'rm -rf /')}")

    auto_approve.engage_kill_switch(True)
    print(f"    KILL SWITCH engaged  : {gov_tools.call('calculator', '1+1')}")
    print(f"    audit entries        : {len(auto_approve.audit)} actions recorded")

    print("\n[3] Ship checklist: see docs/SHIP_CHECKLIST.md")
    print("\nShipped: agents -> patterns -> skills -> subagents -> coordinator -> swarm ->")
    print("         frameworks (LangGraph/CrewAI/AutoGen) -> protocols -> memory/RAG ->")
    print("         evals -> production -> governance.  OrchestraKit 1.0.0.")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
