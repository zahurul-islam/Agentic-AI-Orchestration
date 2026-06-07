# OrchestraKit · Chapter 5 — Introduction to Subagents
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Subagents — isolating context for side tasks.

The problem: an agent's reasoning lives in its context window (its message history, the `h_t` from
Chapter 1). Some side tasks are *noisy* — "read this 40-page source and pull out the three relevant
facts." If the parent does that itself, 40 pages of text land in its window forever: every later
turn re-pays the (quadratic, Chapter 2) attention cost on tokens it no longer needs, and the signal
drowns in noise.

The fix is a **subagent**: spawn a worker with its OWN fresh context, let it chew through the noisy
material in isolation, and merge only the *compact result* back into the parent. The parent's window
stays small and on-topic; the expensive bulk never touches it.

This is the first real act of orchestration — one agent delegating to another — and the isolation
discipline here is what later lets a swarm of 100 agents run without any single context exploding.

    Subagent     : runs a worker Agent on a task in an isolated context (no parent history in, only
                   a result out), and measures exactly what it cost.
    merge_result : folds a subagent's compact result back into the parent history (optionally
                   compressed further), returning a NEW history (immutable, per our coding rules).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from orchestrakit.core.agent import Agent
from orchestrakit.core.llm import LLMClient, Usage
from orchestrakit.core.message import Message


@dataclass(frozen=True, slots=True)
class SubagentResult:
    """What a subagent hands back. `usage` is what the SUBAGENT consumed — tokens that stayed in
    its isolated window and never entered the parent's context."""

    name: str
    task: str
    output: str
    usage: Usage = field(default_factory=Usage)


class Subagent:
    """Wraps a worker so it runs in an isolated context and reports its own cost.

    Pass either an `Agent` (run via one isolated `step`) or a custom `runner` callable (e.g. to
    drive a ReActAgent: `runner=lambda t: react.run(t).answer`). Provide the worker's `client` to
    measure the subagent's token usage as a delta.
    """

    def __init__(
        self,
        name: str,
        worker: Agent | None = None,
        *,
        runner: Callable[[str], str] | None = None,
        client: LLMClient | None = None,
    ) -> None:
        if worker is None and runner is None:
            raise ValueError("Subagent needs a worker Agent or a runner callable")
        self.name = name
        self.worker = worker
        self._runner = runner
        self.client = client

    def run(self, task: str) -> SubagentResult:
        """Execute the task in ISOLATION — the worker sees only `task`, never the parent's history."""
        before = self.client.total_usage if self.client else Usage()
        if self._runner is not None:
            output = self._runner(task)
        else:
            assert self.worker is not None
            output = self.worker.step(task).content  # history defaults to () -> fresh context
        usage = (self.client.total_usage - before) if self.client else Usage()
        return SubagentResult(name=self.name, task=task, output=output, usage=usage)


# A merged note longer than this many characters is treated as malformed and rejected, so a
# runaway worker cannot dump an unbounded payload into the parent's context. Generous by default;
# callers tighten it for stricter contexts.
MAX_MERGED_CHARS = 16_000


def merge_result(
    history: Sequence[Message],
    result: SubagentResult,
    *,
    compress: Callable[[str], str] | None = None,
    max_chars: int = MAX_MERGED_CHARS,
) -> list[Message]:
    """Return a NEW parent history with the subagent's (optionally compressed) result appended.

    This is the **robustness contract** of a delegation (Section 5.8): a bad worker must not be able
    to corrupt the parent's context. Only a *success* — a well-formed, non-empty string output —
    appends a result note. Every other terminal state is handled explicitly rather than silently:

      • empty / whitespace-only output  -> append an explicit ``[subagent:NAME] (no result)`` note;
      • malformed output (non-``str``, or a ``compress`` that raises / returns junk)
                                        -> append an explicit ``[subagent:NAME] (malformed result)``;
      • oversized output (> ``max_chars`` after compression)
                                        -> append an explicit ``[subagent:NAME] (result too large)``.

    In no case is an unvalidated payload appended as if it were a real result, and in no case is the
    parent's *prior* history mutated — the function always returns a NEW list (immutability rule),
    so a rejected result never leaves the history in a partial, inconsistent state.

    Only this compact note ever enters the parent's context — never the subagent's input or
    transcript.
    """
    raw = result.output
    if not isinstance(raw, str):
        return [*history, _error_note(result.name, "malformed result")]
    if not raw.strip():
        return [*history, _error_note(result.name, "no result")]

    try:
        payload = compress(raw) if compress else raw
    except Exception:  # a compressor that blows up must not crash the merge
        return [*history, _error_note(result.name, "malformed result")]
    if not isinstance(payload, str) or not payload.strip():
        return [*history, _error_note(result.name, "malformed result")]
    if len(payload) > max_chars:
        return [*history, _error_note(result.name, "result too large")]

    note = Message.user(f"[subagent:{result.name}] {payload}", name=result.name)
    return [*history, note]


def _error_note(name: str, reason: str) -> Message:
    """A visible, well-formed placeholder for a failed delegation, so the parent records *that* a
    worker failed without admitting the bad payload into its context."""
    return Message.user(f"[subagent:{name}] ({reason})", name=name)
