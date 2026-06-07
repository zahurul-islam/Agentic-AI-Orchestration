# OrchestraKit · Chapter 5 — Introduction to Subagents  ·  STARTER
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Delegation with **context isolation and merging** — your turn.

A subagent runs a worker in its own context with its own cost meter (token accounting, not an
enforced ceiling) — it sees only the subtask handed
to it. When it finishes, only a *compact note* of its result is merged into the lead's context. The
token-heavy work stays isolated; the lead's context grows by a sentence, not a transcript.

WHAT IS ALREADY DONE FOR YOU:
  • `Subagent` (the isolation wrapper) and `merge_result` (append a compact note to the lead history).
  • `DelegationReport` (with `subagent_tokens` and `context_chars` properties).
  • `LLMAgent` / `ScriptedProvider` for offline, deterministic workers.

WHAT YOU IMPLEMENT (TODO 1–3):
  1. `build_subagent(name, client)` — wrap an `LLMAgent` worker in a `Subagent` (own client/context).
  2. `clip(text, limit)`           — the compressor: trim a long output to `limit` chars.
  3. `run_team(subtasks, …)`       — delegate each subtask to an ISOLATED subagent, merge each result.

    cd learn/ch05-introduction-to-subagents && ./setup.sh && source .venv/bin/activate
    pytest tests        # red until the three TODOs are done
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

# --- make the shared OrchestraKit package importable when run directly (no install needed) ---
import sys as _sys
from pathlib import Path as _Path
_ork_root = next((p for p in _Path(__file__).resolve().parents if (p / "orchestrakit").is_dir()), None)
if _ork_root and str(_ork_root) not in _sys.path:
    _sys.path.insert(0, str(_ork_root))
# ----------------------------------------------------------------------------------------------

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.llm_agent import LLMAgent
from orchestrakit.core.message import Message
from orchestrakit.core.providers.scripted import ScriptedProvider
from orchestrakit.runtime.subagent import Subagent, SubagentResult, merge_result


def build_subagent(name: str, client: LLMClient) -> Subagent:
    """TODO 1 — wrap an LLM worker in a subagent with its own isolated client/context.

      • ``worker = LLMAgent(name, client, system_prompt=f"You are the {name}. Do the delegated subtask.")``
      • return ``Subagent(name, worker=worker, client=client)``  (pass `client` so usage is measured)
    """
    raise NotImplementedError("TODO 1 — build a Subagent wrapping an LLMAgent worker")


def clip(text: str, limit: int = 80) -> str:
    """TODO 2 — the compressor: collapse whitespace and trim to `limit` chars.

      • Normalize whitespace: ``text = " ".join(text.split())``.
      • If ``len(text) <= limit`` return it unchanged; else return the first ``limit-1`` chars
        (right-stripped) followed by an ellipsis ``"…"`` so the result is exactly `limit` chars.
    """
    raise NotImplementedError("TODO 2 — clip long output to `limit` characters")


@dataclass
class DelegationReport:
    results: list[SubagentResult]
    history: list[Message] = field(default_factory=list)

    @property
    def subagent_tokens(self) -> int:
        return sum(r.usage.total_tokens for r in self.results)

    @property
    def context_chars(self) -> int:
        return sum(len(m.content) for m in self.history)


def run_team(
    subtasks: list[tuple[str, str]],
    *,
    make_client: Callable[[str, str], LLMClient],
    compress: Callable[[str], str] | None = clip,
) -> DelegationReport:
    """TODO 3 — delegate each ``(name, task)`` to an isolated subagent and merge the results.

    Sketch:
        history, results = [], []
        for name, task in subtasks:
            sub = build_subagent(name, make_client(name, task))   # fresh, isolated client
            result = sub.run(task)
            results.append(result)
            history = merge_result(history, result, compress=compress)  # only a compact note merges
        return DelegationReport(results=results, history=history)
    """
    raise NotImplementedError("TODO 3 — implement the delegate-and-merge loop")


def delegate(task: str, *, name: str = "researcher", client: LLMClient | None = None) -> SubagentResult:
    """Delegate a single ``task`` to a fresh subagent and return its result (given, for reference)."""
    client = client or LLMClient(
        ScriptedProvider([f"Findings for the delegated task: {task}."]), model="scripted")
    return build_subagent(name, client).run(task)


def main() -> None:  # pragma: no cover
    import sys

    topic = " ".join(sys.argv[1:]) or "state of agentic AI"
    subtasks = [("historian", f"history of {topic}"), ("analyst", f"trends in {topic}")]

    def make_client(name: str, task: str) -> LLMClient:
        return LLMClient(ScriptedProvider([f"[{name}] a long report on '{task}'."]), model="scripted")

    report = run_team(subtasks, make_client=make_client)
    for note in report.history:
        print(f"  {note.content}")


if __name__ == "__main__":
    main()
