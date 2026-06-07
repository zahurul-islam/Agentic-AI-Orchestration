# OrchestraKit · Chapter 5 — Introduction to Subagents  ·  SOLUTION
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Delegation with **context isolation and merging**: a lead fans work out to subagents.

A subagent runs a worker in its own context with its own token *accounting* (a separate cost meter,
not an enforced ceiling) — it sees only the subtask it is handed, never the lead's full history. When it finishes, only a *compact note* of its result is
merged back into the lead's context. That is the whole point of subagents: the expensive,
token-heavy work happens in an isolated window, and the lead's context grows by a sentence, not a
transcript. This is the foundation the multi-agent systems of Chapters 6–7 are built on.

Here the lead delegates several research subtasks, each to an isolated subagent, then merges the
(optionally compressed) results. Everything is deterministic and offline via `ScriptedProvider`.

    python solution/delegate.py "state of agentic AI"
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


# region build
def build_subagent(name: str, client: LLMClient) -> Subagent:
    """Wrap an LLM worker in a subagent so it runs with its OWN isolated client and context."""
    worker = LLMAgent(name, client, system_prompt=f"You are the {name}. Do the delegated subtask.")
    return Subagent(name, worker=worker, client=client)
# endregion


# region team
def clip(text: str, limit: int = 80) -> str:
    """A trivial 'compressor': keep only the first `limit` characters of a subagent's output.

    Real systems summarize with an LLM; the lesson is the same — only a *compact* version of a
    subagent's work should ever enter the lead's context."""
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


@dataclass
class DelegationReport:
    """The outcome of delegating several subtasks: each result, and the lead's merged context."""

    results: list[SubagentResult]
    history: list[Message] = field(default_factory=list)

    @property
    def subagent_tokens(self) -> int:
        """Total tokens the subagents spent — work that stayed in their isolated windows."""
        return sum(r.usage.total_tokens for r in self.results)

    @property
    def context_chars(self) -> int:
        """How many characters actually entered the lead's context (the merged notes)."""
        return sum(len(m.content) for m in self.history)


def run_team(
    subtasks: list[tuple[str, str]],
    *,
    make_client: Callable[[str, str], LLMClient],
    compress: Callable[[str], str] | None = clip,
) -> DelegationReport:
    """Delegate each ``(name, task)`` to an ISOLATED subagent, then merge the compact results.

    `make_client(name, task)` builds a fresh client per subagent (its own cost meter). After each
    subagent runs, only a compressed note of its output is merged into the lead's history — the
    subagent's input and transcript never touch the lead's context.
    """
    history: list[Message] = []
    results: list[SubagentResult] = []
    for name, task in subtasks:
        sub = build_subagent(name, make_client(name, task))
        result = sub.run(task)                       # runs in isolation, on its own client
        results.append(result)
        history = merge_result(history, result, compress=compress)
    return DelegationReport(results=results, history=history)
# endregion


# region run
def delegate(task: str, *, name: str = "researcher", client: LLMClient | None = None) -> SubagentResult:
    """Delegate a single ``task`` to a fresh subagent and return its result (output + usage)."""
    client = client or LLMClient(
        ScriptedProvider([f"Findings for the delegated task: {task}."]), model="scripted")
    return build_subagent(name, client).run(task)
# endregion


def main() -> None:  # pragma: no cover
    import sys

    topic = " ".join(sys.argv[1:]) or "state of agentic AI"
    subtasks = [("historian", f"history of {topic}"),
                ("analyst", f"current trends in {topic}"),
                ("forecaster", f"future of {topic}")]

    def make_client(name: str, task: str) -> LLMClient:
        return LLMClient(ScriptedProvider(
            [f"[{name}] A detailed, long-winded report on '{task}' that runs to many tokens."]),
            model="scripted")

    report = run_team(subtasks, make_client=make_client)
    for note in report.history:
        print(f"  {note.content}")
    print(f"\nsubagent tokens (isolated): {report.subagent_tokens}  "
          f"| chars merged into lead context: {report.context_chars}")


if __name__ == "__main__":
    main()
