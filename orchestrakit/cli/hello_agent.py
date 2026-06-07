# OrchestraKit · Chapter 1 — Introduction to Agentic AI
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""`hello-agent` — the first runnable thing in OrchestraKit.

Usage:
    hello-agent "your message here"
    hello-agent              # drops into a tiny interactive REPL

It instantiates an EchoAgent and runs one perceive→reason→act step, printing each beat of the
loop so you can *see* the agent think. This is the "hello world" of the whole book.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence

from orchestrakit.core.echo import EchoAgent
from orchestrakit.core.message import Message


def run_once(agent: EchoAgent, observation: str) -> Message:
    """Run one loop and narrate each beat to stdout. Returns the agent's output message."""
    perceived = agent.perceive(observation)
    print(f"  perceive → {len(perceived)} message(s) of context")
    reply = agent.step(observation)
    print("  reason   → produced a response")
    print(f"  act      → {reply}")
    return reply


def _interactive(agent: EchoAgent) -> int:
    print("hello-agent REPL — type a message, or 'quit' to exit.")
    history: list[Message] = []
    while True:
        try:
            line = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if line.lower() in {"quit", "exit"}:
            return 0
        if not line:
            continue
        reply = agent.step(line, history)
        print(reply)
        history = [*history, Message.user(line), reply]


def main(argv: Sequence[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    agent = EchoAgent()
    if not argv:
        return _interactive(agent)
    observation = " ".join(argv)
    print(f"Agent {agent.name!r} is running one perceive→reason→act loop:")
    run_once(agent, observation)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
