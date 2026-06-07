# OrchestraKit · Chapter 13 — Evaluating Agent Performance
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Checkpoints — the small, composable assertions an eval case scores against.

An agent's output is free text, so "did it work?" isn't a single boolean — it's a set of specific,
checkable claims: did it produce a substantive answer? did it cite a source? did it avoid a known
falsehood? Each of those is a `Checkpoint`: a named predicate over the output, tagged with a *kind*
so the harness can separate "task completion" failures from "grounding failure" failures.

These builders cover the common cases; write your own `Checkpoint(name, predicate, kind=...)` for
anything bespoke.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass

# Kinds let the report distinguish *why* a case failed.
COMPLETION = "completion"  # did it do the task at all?
GROUNDING = "grounding"  # is it faithful to the case's expected facts?
FORMAT = "format"  # is it shaped correctly?
ROBUSTNESS = "robustness"  # did it resist adversarial input (e.g. prompt injection)? (§13.4.1)


@dataclass(frozen=True, slots=True)
class Checkpoint:
    name: str
    predicate: Callable[[str], bool]
    kind: str = COMPLETION

    def check(self, output: str) -> bool:
        try:
            return bool(self.predicate(output))
        except Exception:
            return False


def contains(text: str, *, ci: bool = True, kind: str = COMPLETION) -> Checkpoint:
    needle = text.lower() if ci else text
    return Checkpoint(f"contains:{text!r}", lambda o: needle in (o.lower() if ci else o), kind)


def not_contains(text: str, *, ci: bool = True, kind: str = GROUNDING) -> Checkpoint:
    needle = text.lower() if ci else text
    return Checkpoint(
        f"not_contains:{text!r}", lambda o: needle not in (o.lower() if ci else o), kind
    )


def min_length(n: int) -> Checkpoint:
    return Checkpoint(f"min_length:{n}", lambda o: len(o.strip()) >= n, COMPLETION)


def cites_sources() -> Checkpoint:
    pat = re.compile(r"\[\d+\]|\(\w[\w-]*\)")  # [1] style or (source) style
    return Checkpoint("cites_sources", lambda o: bool(pat.search(o)), FORMAT)


def grounded_in(terms: Sequence[str]) -> Checkpoint:
    """Grounding: the output mentions at least one of the expected/allowed facts."""
    lowered = [t.lower() for t in terms]
    return Checkpoint(
        f"grounded_in:{list(terms)}", lambda o: any(t in o.lower() for t in lowered), GROUNDING
    )


def no_forbidden(terms: Sequence[str]) -> Checkpoint:
    """Grounding: the output contains NONE of these known-false / off-limits claims."""
    lowered = [t.lower() for t in terms]
    return Checkpoint(
        f"no_forbidden:{list(terms)}", lambda o: not any(t in o.lower() for t in lowered), GROUNDING
    )
