# OrchestraKit · Chapter 2 — LLM Fundamentals for Agents  ·  STARTER
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Getting *reliable* structured output from an *unreliable* model — your turn.

A raw LLM call returns free text. An agent needs something a program can trust. You make the model
answer in a tiny tagged format, parse it, validate it, and repair it when the model gets it wrong::

    ANSWER: <one-paragraph answer>
    CONFIDENCE: <a number from 0.0 to 1.0>

WHAT IS ALREADY DONE FOR YOU:
  • `SYSTEM_PROMPT` / `REPAIR_PROMPT` — the instructions that pin the output contract.
  • `Reply`, `Turn`, `MalformedReply` — the value types.
  • The `LLMClient` (retries + token/cost accounting) and `ScriptedProvider` for offline tests.

WHAT YOU IMPLEMENT (marked TODO 1–2):
  1. `parse_reply(text)` — extract + validate ANSWER and CONFIDENCE, or raise `MalformedReply`.
  2. `ResearchAssistant.ask(question)` — call the model, parse, and run the repair loop.

    cd learn/ch02-llm-fundamentals-for-agents && ./setup.sh && source .venv/bin/activate
    ORK_TARGET=starter pytest tests   # red until the two TODOs are done, green once they are
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# --- make the shared OrchestraKit package importable when run directly (no install needed) ---
import sys as _sys
from pathlib import Path as _Path
_ork_root = next((p for p in _Path(__file__).resolve().parents if (p / "orchestrakit").is_dir()), None)
if _ork_root and str(_ork_root) not in _sys.path:
    _sys.path.insert(0, str(_ork_root))
# ----------------------------------------------------------------------------------------------

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.message import Message
from orchestrakit.core.providers.scripted import ScriptedProvider


# ── Prompts (provided) ──────────────────────────────────────────────────────────────────────
SYSTEM_PROMPT = (
    "You are a precise research assistant. Answer the user's question, then ALWAYS end with your "
    "answer in EXACTLY this format on two lines:\n"
    "ANSWER: <one short paragraph>\n"
    "CONFIDENCE: <a number between 0.0 and 1.0>"
)

REPAIR_PROMPT = (
    "Your previous reply did not follow the required format. Reply again, ending with EXACTLY:\n"
    "ANSWER: <one short paragraph>\n"
    "CONFIDENCE: <a number between 0.0 and 1.0>"
)


# ── Value types (provided) ────────────────────────────────────────────────────────────────────
class MalformedReply(ValueError):
    """Raised when a model response does not match the required ANSWER/CONFIDENCE contract."""


@dataclass(frozen=True)
class Reply:
    answer: str
    confidence: float


@dataclass
class Turn:
    reply: Reply
    ok: bool
    attempts: int
    total_tokens: int
    cost_usd: float


# ── YOUR WORK ───────────────────────────────────────────────────────────────────────────────
def parse_reply(text: str) -> Reply:
    """TODO 1 — extract and validate an ANSWER/CONFIDENCE reply.

      • Find an ``ANSWER: <text>`` and a ``CONFIDENCE: <number>`` in `text` (a regex is easiest;
        try ``re.search(r"ANSWER:\\s*(.+)", text)`` and a numeric pattern for the confidence).
      • Raise `MalformedReply` if either is missing, the ANSWER is empty, or the confidence is not
        a float in [0.0, 1.0].
      • Otherwise return ``Reply(answer=<stripped answer>, confidence=<float>)``.
    """
    raise NotImplementedError("parse_reply — extract + validate ANSWER / CONFIDENCE")


class ResearchAssistant:
    """An LLM assistant that insists on structured output and repairs malformed replies once."""

    def __init__(self, client: LLMClient, *, max_repairs: int = 1) -> None:
        self.client = client
        self.max_repairs = max_repairs

    def ask(self, question: str) -> Turn:
        """TODO 2 — call the model, parse the reply, and run the repair loop.

        Sketch:
            self.client.reset_accounting()
            messages = [Message.system(SYSTEM_PROMPT), Message.user(question)]
            for attempt in range(1, self.max_repairs + 2):     # 1 initial + max_repairs follow-ups
                response = self.client.complete(messages)
                try:
                    reply = parse_reply(response.content)
                except MalformedReply:
                    # feed the bad reply back + a corrective instruction, then loop
                    messages.append(Message.assistant(response.content, name="assistant"))
                    messages.append(Message.user(REPAIR_PROMPT))
                    continue
                return Turn(reply, ok=True, attempts=attempt,
                            total_tokens=self.client.total_usage.total_tokens,
                            cost_usd=self.client.total_cost)
            # repairs exhausted → return a not-ok fallback with confidence 0.0
            return Turn(Reply(response.content.strip(), 0.0), ok=False,
                        attempts=self.max_repairs + 1,
                        total_tokens=self.client.total_usage.total_tokens,
                        cost_usd=self.client.total_cost)
        """
        raise NotImplementedError("ResearchAssistant.ask — implement the parse + repair loop")


# ── Entry point (provided) ────────────────────────────────────────────────────────────────────
def _default_client() -> LLMClient:
    return LLMClient(
        ScriptedProvider(["ANSWER: An agent is an LLM paired with tools, memory, and a control "
                          "loop.\nCONFIDENCE: 0.9"]),
        model="scripted")


def ask(question: str, *, client: LLMClient | None = None, max_repairs: int = 1) -> Turn:
    return ResearchAssistant(client or _default_client(), max_repairs=max_repairs).ask(question)


def main() -> None:  # pragma: no cover
    import sys

    question = " ".join(sys.argv[1:]) or "what is an agent?"
    turn = ask(question)
    print(f"Q: {question}\nA: {turn.reply.answer}")
    print(f"   confidence={turn.reply.confidence}  ok={turn.ok}  attempts={turn.attempts}")


if __name__ == "__main__":
    main()
