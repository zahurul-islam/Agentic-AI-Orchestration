# OrchestraKit · Chapter 1 — Introduction to Agentic AI  ·  STARTER
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Your first *real* agent: a tool-using loop — your turn.

A chatbot stops at "reason → reply". An **agent** closes the loop: it REASONS what to do, ACTS on
the world (calls a tool), PERCEIVES the result, and repeats until it can answer — bounded by a step
budget so it can never loop forever. You implement that loop here, by hand (no LLM yet — that is
Chapter 2; no formal ReAct/registry yet — that is Chapter 3).

WHAT IS ALREADY DONE FOR YOU (read it, don't rewrite it):
  • `TOOLS` — three plain-function tools: `calc`, `word_count`, `lookup`.
  • `Action` + `serialize_action` / `parse_action` — the one-line command protocol
    (`CALL calc {"expr": "2+2"}` / `FINAL: 4`) the agent speaks. An LLM will emit this same
    format in Chapter 3.
  • `RunResult` and the `_extract_expr` / `_quoted_or_rest` / `_topic_of` text helpers.

WHAT YOU IMPLEMENT (four small methods on `ToolAgent`, marked TODO 1–4 below):
  1. `decide`  — the POLICY: choose the next Action from the goal + results so far.
  2. `reason`  — pull goal + tool results out of the perceived messages, then serialize `decide`.
  3. `act`     — execute a command: run the chosen tool, or emit the final answer.
  4. `run`     — the LOOP: perceive → reason → act, feeding each result back, until FINAL or budget.

    cd learn/ch01-introduction-to-agentic-ai && ./setup.sh && source .venv/bin/activate
    pytest tests                     # runs the reference solution — green out of the box
    ORK_TARGET=starter pytest tests  # tests THIS file — red until the four TODOs are done
"""

from __future__ import annotations

import ast
import json
import operator as _op
import re
from collections.abc import Sequence
from dataclasses import dataclass, field

# --- make the shared OrchestraKit package importable when run directly (no install needed) ---
import sys as _sys
from pathlib import Path as _Path
_ork_root = next((p for p in _Path(__file__).resolve().parents if (p / "orchestrakit").is_dir()), None)
if _ork_root and str(_ork_root) not in _sys.path:
    _sys.path.insert(0, str(_ork_root))
# ----------------------------------------------------------------------------------------------

from orchestrakit.core.agent import Agent
from orchestrakit.core.message import Message


# ── Tools (provided) ──────────────────────────────────────────────────────────────────────────
# A tool is just a named function the agent can call as an action. Each takes JSON-able args and
# returns a short string the agent reads back as an observation.

_ARITH_OPS = {
    ast.Add: _op.add, ast.Sub: _op.sub, ast.Mult: _op.mul, ast.Div: _op.truediv,
    ast.Pow: _op.pow, ast.Mod: _op.mod, ast.USub: _op.neg, ast.UAdd: _op.pos,
}


def _safe_eval(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _ARITH_OPS:
        return _ARITH_OPS[type(node.op)](_safe_eval(node.left), _safe_eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ARITH_OPS:
        return _ARITH_OPS[type(node.op)](_safe_eval(node.operand))
    raise ValueError("unsupported expression")


def calc(expr: str) -> str:
    """``calc("12 * (3 + 4)") -> "84"``"""
    try:
        value = _safe_eval(ast.parse(expr, mode="eval").body)
    except Exception:
        return f"calc error: cannot evaluate {expr!r}"
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value)


def word_count(text: str) -> str:
    """``word_count("the quick brown fox") -> "4"``"""
    return str(len(text.split()))


_KB = {
    "agent": "An agent perceives its situation, reasons about what to do, and acts in a loop.",
    "orchestration": "Orchestration is coordinating several agents so they divide labor toward a goal.",
    "react": "ReAct is a pattern that interleaves reasoning steps with tool actions.",
    "tool": "A tool is a function an agent can call as an action to affect or query the world.",
}


def lookup(topic: str) -> str:
    return _KB.get(topic.strip().lower(), f"no entry for {topic.strip()!r}")


TOOLS = {"calc": calc, "word_count": word_count, "lookup": lookup}


# ── Action protocol (provided) ────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Action:
    """What the agent decided to do this step: call a tool, or finish with an answer."""

    kind: str  # "call" or "final"
    tool: str = ""
    args: dict = field(default_factory=dict)
    answer: str = ""


def serialize_action(action: Action) -> str:
    if action.kind == "final":
        return f"FINAL: {action.answer}"
    return f"CALL {action.tool} {json.dumps(action.args)}"


def parse_action(command: str) -> Action:
    command = command.strip()
    if command.startswith("FINAL:"):
        return Action("final", answer=command[len("FINAL:"):].strip())
    if command.startswith("CALL "):
        tool, _, raw = command[len("CALL "):].strip().partition(" ")
        args = json.loads(raw) if raw.strip() else {}
        return Action("call", tool=tool, args=args)
    return Action("final", answer=command)


@dataclass
class RunResult:
    """The outcome of a full loop: the final answer, the step count, and a transcript."""

    answer: str
    steps: int
    transcript: list[tuple[str, str]]  # (action command, observation) per step


# ── The agent — YOUR WORK is the four TODOs ─────────────────────────────────────────────────────
class ToolAgent(Agent):
    """An agent that closes the loop by calling tools until it can answer."""

    SYSTEM = "You are a tool-using agent. Call a tool, read its result, then answer."

    def __init__(self, name: str = "tool-agent", tools: dict | None = None, max_steps: int = 5) -> None:
        super().__init__(name, system_prompt=self.SYSTEM)
        self.tools = TOOLS if tools is None else tools
        self.max_steps = max_steps

    def decide(self, goal: str, scratchpad: Sequence[str]) -> Action:
        """TODO 1 — the POLICY. Return the next `Action` to take.

        Logic to implement:
          • If `scratchpad` is non-empty, a tool has already reported back, so you have your answer:
            return ``Action("final", answer=scratchpad[-1])``  (this is what closes the loop).
          • Otherwise route the GOAL to a tool:
              - arithmetic:  ``expr = _extract_expr(goal)``; if not None →
                             ``Action("call", tool="calc", args={"expr": expr})``
              - word count:  goal mentions "word" and ("count" or "how many") →
                             ``Action("call", tool="word_count", args={"text": _quoted_or_rest(goal)})``
              - lookup:      goal starts with "what is"/"what's"/"define"/"look up"/"lookup" →
                             ``Action("call", tool="lookup", args={"topic": _topic_of(goal)})``
          • If nothing matches, finish with a helpful capability message, e.g.
            ``Action("final", answer="I can evaluate arithmetic, count words, or look up a topic.")``
        """
        raise NotImplementedError("ToolAgent.decide — choose the next Action")

    def reason(self, messages: Sequence[Message]) -> str:
        """TODO 2 — turn the perceived `messages` into a one-line action command.

          • The GOAL is the latest user message: the content of the message whose
            ``m.role.value == "user"``.
          • The SCRATCHPAD is the list of tool observations so far: the contents of messages whose
            ``m.role.value == "tool"``.
          • Return ``serialize_action(self.decide(goal, scratchpad))``.
        """
        raise NotImplementedError("ToolAgent.reason — derive goal + scratchpad, then serialize decide()")

    def act(self, reasoning: str) -> Message:
        """TODO 3 — execute the action command and return a Message.

          • ``action = parse_action(reasoning)``
          • final → ``Message.assistant(action.answer, name=self.name)``
          • call  → look up ``self.tools.get(action.tool)``:
                      - unknown tool → ``Message.tool(f"error: unknown tool {action.tool!r}", name=...)``
                      - known tool   → run it ``tool(**action.args)`` and wrap the result with
                                       ``Message.tool(result, name=action.tool)``
        """
        raise NotImplementedError("ToolAgent.act — run the tool, or emit the final answer")

    def run(self, goal: str) -> RunResult:
        """TODO 4 — the LOOP. Drive perceive → reason → act until FINAL or the step budget.

        Sketch:
            scratchpad, transcript = [], []
            for step in range(1, self.max_steps + 1):
                history  = [Message.tool(obs) for obs in scratchpad]      # results so far
                messages = self.perceive(goal, history)                  # PERCEIVE
                command  = self.reason(messages)                         # REASON
                result   = self.act(command)                             # ACT
                transcript.append((command, result.content))
                if parse_action(command).kind == "final":
                    return RunResult(result.content, step, transcript)
                scratchpad.append(result.content)                        # feed the result back
            return RunResult("(no answer: step budget exhausted)", self.max_steps, transcript)
        """
        raise NotImplementedError("ToolAgent.run — implement the perceive→reason→act loop")


# ── Text helpers (provided) ─────────────────────────────────────────────────────────────────────
def _extract_expr(text: str) -> str | None:
    candidates = re.findall(r"[-+*/%^().\d\s]+", text)
    best = max((c.strip() for c in candidates), key=len, default="")
    has_digit = any(ch.isdigit() for ch in best)
    has_op = any(ch in best for ch in "+-*/%^")
    return best if (has_digit and has_op) else None


def _quoted_or_rest(text: str) -> str:
    quoted = re.search(r"['\"](.+?)['\"]", text)
    if quoted:
        return quoted.group(1)
    tail = re.split(r"\bin\b|:", text, maxsplit=1)
    return tail[-1].strip() if len(tail) > 1 else text


def _topic_of(text: str) -> str:
    topic = re.sub(r"^(what is|what's|define|look up|lookup)\s+", "", text.strip(), flags=re.I)
    return topic.strip().rstrip("?.! ").strip()


def solve(goal: str) -> RunResult:
    return ToolAgent().run(goal)


def main() -> None:  # pragma: no cover
    import sys

    goal = " ".join(sys.argv[1:]) or "what is 12 * (3 + 4)?"
    result = solve(goal)
    print(f"goal   : {goal}")
    for i, (command, observation) in enumerate(result.transcript, 1):
        print(f"step {i}: {command}")
        print(f"        observation: {observation}")
    print(f"answer : {result.answer}  (in {result.steps} steps)")


if __name__ == "__main__":
    main()
