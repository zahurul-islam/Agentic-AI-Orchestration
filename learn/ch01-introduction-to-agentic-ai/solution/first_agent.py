# OrchestraKit · Chapter 1 — Introduction to Agentic AI  ·  SOLUTION
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Your first *real* agent: a tool-using loop.

A chatbot stops at "reason → reply". An **agent** closes the loop: it REASONS about what to do,
ACTS on the world (here, by calling a tool), PERCEIVES the result of that action, and repeats until
it can answer — or it runs out of budget. That loop is the whole idea of this book, and you build a
working version of it here, by hand.

There is no LLM yet (that arrives in Chapter 2) and no formal ReAct prompt or tool *registry* (that
arrives in Chapter 3). Instead the agent's policy is hand-written rules, and the tools are three
plain Python functions. The point is the *control flow*: how reason → act → perceive threads
through multiple steps and how a stop condition keeps it from looping forever.

The agent emits its decision as a one-line **action command** — ``CALL calc {"expr": "2+2"}`` or
``FINAL: 4`` — which is exactly the shape an LLM will later be prompted to produce in Chapter 3's
ReAct loop. Same format, different brain.

    cd learn/ch01-introduction-to-agentic-ai && ./setup.sh && source .venv/bin/activate
    python solution/first_agent.py "what is 12 * (3 + 4)?"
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


# region tools
# A *tool* is just a named function the agent can call as an action. Each takes simple JSON-able
# arguments and returns a short string the agent reads back as an observation. (Chapter 3 turns this
# informal idea into a typed ToolRegistry; here, a plain dict is enough to learn the loop.)

_ARITH_OPS = {
    ast.Add: _op.add, ast.Sub: _op.sub, ast.Mult: _op.mul, ast.Div: _op.truediv,
    ast.Pow: _op.pow, ast.Mod: _op.mod, ast.USub: _op.neg, ast.UAdd: _op.pos,
}


def _safe_eval(node: ast.AST) -> float:
    """Evaluate an arithmetic AST over a whitelist — never ``eval()`` untrusted text."""
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _ARITH_OPS:
        return _ARITH_OPS[type(node.op)](_safe_eval(node.left), _safe_eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ARITH_OPS:
        return _ARITH_OPS[type(node.op)](_safe_eval(node.operand))
    raise ValueError("unsupported expression")


def calc(expr: str) -> str:
    """Evaluate a basic arithmetic expression, e.g. ``calc("12 * (3 + 4)") -> "84"``."""
    try:
        value = _safe_eval(ast.parse(expr, mode="eval").body)
    except Exception:
        return f"calc error: cannot evaluate {expr!r}"
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value)


def word_count(text: str) -> str:
    """Count whitespace-separated words, e.g. ``word_count("the quick brown fox") -> "4"``."""
    return str(len(text.split()))


_KB = {
    "agent": "An agent perceives its situation, reasons about what to do, and acts in a loop.",
    "orchestration": "Orchestration is coordinating several agents so they divide labor toward a goal.",
    "react": "ReAct is a pattern that interleaves reasoning steps with tool actions.",
    "tool": "A tool is a function an agent can call as an action to affect or query the world.",
}


def lookup(topic: str) -> str:
    """Return a one-line fact about a known topic, or a clear miss."""
    return _KB.get(topic.strip().lower(), f"no entry for {topic.strip()!r}")


TOOLS = {"calc": calc, "word_count": word_count, "lookup": lookup}
# endregion


# region action
@dataclass(frozen=True)
class Action:
    """What the agent decided to do this step: call a tool, or finish with an answer."""

    kind: str  # "call" or "final"
    tool: str = ""
    args: dict = field(default_factory=dict)
    answer: str = ""


def serialize_action(action: Action) -> str:
    """Render an Action as the one-line command the act-step parses (the ReAct-style format)."""
    if action.kind == "final":
        return f"FINAL: {action.answer}"
    return f"CALL {action.tool} {json.dumps(action.args)}"


def parse_action(command: str) -> Action:
    """Inverse of `serialize_action`: turn a command line back into an Action."""
    command = command.strip()
    if command.startswith("FINAL:"):
        return Action("final", answer=command[len("FINAL:"):].strip())
    if command.startswith("CALL "):
        tool, _, raw = command[len("CALL "):].strip().partition(" ")
        args = json.loads(raw) if raw.strip() else {}
        return Action("call", tool=tool, args=args)
    return Action("final", answer=command)  # be forgiving: treat anything else as a final answer
# endregion


# region agent
@dataclass
class RunResult:
    """The outcome of a full loop: the final answer, how many steps it took, and a transcript."""

    answer: str
    steps: int
    transcript: list[tuple[str, str]]  # (action command, observation) per step


class ToolAgent(Agent):
    """An agent that closes the loop by calling tools until it can answer.

    It overrides the three beats of `Agent`: `reason` chooses the next action, `act` executes it,
    and `run` drives perceive → reason → act repeatedly, feeding each tool result back in as the
    next observation, bounded by `max_steps`.
    """

    SYSTEM = "You are a tool-using agent. Call a tool, read its result, then answer."

    def __init__(self, name: str = "tool-agent", tools: dict | None = None, max_steps: int = 5) -> None:
        super().__init__(name, system_prompt=self.SYSTEM)
        self.tools = TOOLS if tools is None else tools
        self.max_steps = max_steps

    # The POLICY. Chapter 1 hand-writes it; Chapter 3 replaces it with an LLM, same interface.
    def decide(self, goal: str, scratchpad: Sequence[str]) -> Action:
        """Pick the next Action given the goal and the tool results gathered so far.

        Rule of thumb: if a tool has already reported back (the scratchpad is non-empty), we have
        what we need — finish. Otherwise route the goal to the right tool.
        """
        if scratchpad:  # a tool already answered → close the loop with its result
            return Action("final", answer=scratchpad[-1])

        text = goal.strip()
        low = text.lower()
        expr = _extract_expr(text)
        if expr is not None:
            return Action("call", tool="calc", args={"expr": expr})
        if "word" in low and ("count" in low or "how many" in low):
            return Action("call", tool="word_count", args={"text": _quoted_or_rest(text)})
        if low.startswith(("what is", "what's", "define", "look up", "lookup")):
            return Action("call", tool="lookup", args={"topic": _topic_of(text)})
        return Action("final", answer="I can evaluate arithmetic, count words, or look up a topic.")

    # REASON: build the action command from the perceived context (a string — an LLM emits one too).
    def reason(self, messages: Sequence[Message]) -> str:
        goal = next((m.content for m in messages if m.role.value == "user"), "")
        scratchpad = [m.content for m in messages if m.role.value == "tool"]
        return serialize_action(self.decide(goal, scratchpad))

    # ACT: execute the command — run the chosen tool, or emit the final answer.
    def act(self, reasoning: str) -> Message:
        action = parse_action(reasoning)
        if action.kind == "final":
            return Message.assistant(action.answer, name=self.name)
        tool = self.tools.get(action.tool)
        if tool is None:
            return Message.tool(f"error: unknown tool {action.tool!r}", name=action.tool or "tool")
        return Message.tool(tool(**action.args), name=action.tool)

    # The LOOP: perceive → reason → act, threading each observation back, until FINAL or budget.
    def run(self, goal: str) -> RunResult:
        scratchpad: list[str] = []
        transcript: list[tuple[str, str]] = []
        for step in range(1, self.max_steps + 1):
            history = [Message.tool(obs) for obs in scratchpad]
            messages = self.perceive(goal, history)        # PERCEIVE: goal + results so far
            command = self.reason(messages)                # REASON:  choose the next action
            result = self.act(command)                     # ACT:     run the tool / finish
            transcript.append((command, result.content))
            if parse_action(command).kind == "final":
                return RunResult(answer=result.content, steps=step, transcript=transcript)
            scratchpad.append(result.content)              # PERCEIVE next: feed the result back
        return RunResult(answer="(no answer: step budget exhausted)", steps=self.max_steps,
                         transcript=transcript)
# endregion


# region run
def _extract_expr(text: str) -> str | None:
    """Pull an arithmetic expression out of a goal, or return None if there isn't one."""
    candidates = re.findall(r"[-+*/%^().\d\s]+", text)
    best = max((c.strip() for c in candidates), key=len, default="")
    has_digit = any(ch.isdigit() for ch in best)
    has_op = any(ch in best for ch in "+-*/%^")
    return best if (has_digit and has_op) else None


def _quoted_or_rest(text: str) -> str:
    """Return the text inside quotes if present, else everything after the first colon / 'in'."""
    quoted = re.search(r"['\"](.+?)['\"]", text)
    if quoted:
        return quoted.group(1)
    tail = re.split(r"\bin\b|:", text, maxsplit=1)
    return tail[-1].strip() if len(tail) > 1 else text


def _topic_of(text: str) -> str:
    """Strip a leading question stem and trailing punctuation to get the topic to look up."""
    topic = re.sub(r"^(what is|what's|define|look up|lookup)\s+", "", text.strip(), flags=re.I)
    return topic.strip().rstrip("?.! ").strip()


def solve(goal: str) -> RunResult:
    """Convenience entry point used by the tests and the CLI."""
    return ToolAgent().run(goal)
# endregion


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
