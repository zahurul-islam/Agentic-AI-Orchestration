# OrchestraKit · Chapter 2 — LLM Fundamentals for Agents  ·  SOLUTION
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Getting *reliable* structured output from an *unreliable* model.

A raw LLM call returns free text — fine for a chat window, useless for an agent that must act on
the result. The core skill of Chapter 2 is turning that free text into something a program can
trust: **prompt for a structured shape, parse it, validate it, and repair it when the model gets
it wrong.** On top of that, the `LLMClient` gives you token/cost accounting and transient-failure
retries for free, so this assistant is both reliable *and* measurable.

The model is asked to answer in a tiny tagged format::

    ANSWER: <one-paragraph answer>
    CONFIDENCE: <a number from 0.0 to 1.0>

`ResearchAssistant.ask` calls the model, parses that into a `Reply`, and — if the model returns
something malformed — sends one corrective follow-up (a minimal *output-repair* loop, the practical
cousin of the Reflexion pattern in Chapter 3). Everything is deterministic and offline because the
tests drive it with `ScriptedProvider`.

    cd learn/ch02-llm-fundamentals-for-agents && ./setup.sh && source .venv/bin/activate
    python solution/llm_assistant.py "what is an agent?"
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
from orchestrakit.core.providers.gemma import build_gemma_client


# region prompt
# The prompt is the control surface over the model's behaviour. We pin BOTH the persona and the
# exact output contract — the agent depends on that contract being machine-parseable.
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
# endregion


# region parse
class MalformedReply(ValueError):
    """Raised when a model response does not match the required ANSWER/CONFIDENCE contract."""


@dataclass(frozen=True)
class Reply:
    """A parsed, validated model answer."""

    answer: str
    confidence: float


_ANSWER_RE = re.compile(r"ANSWER:\s*(?P<answer>.+?)\s*(?:\n|$)", re.IGNORECASE | re.DOTALL)
_CONF_RE = re.compile(r"CONFIDENCE:\s*(?P<conf>[0-9]*\.?[0-9]+)", re.IGNORECASE)


def parse_reply(text: str) -> Reply:
    """Extract and validate an ANSWER/CONFIDENCE reply. Raise `MalformedReply` if it does not fit.

    Validation is strict on purpose: a confidence outside [0, 1] or a missing field is a contract
    violation the agent must notice (and try to repair), not silently accept.
    """
    answer_m = _ANSWER_RE.search(text)
    conf_m = _CONF_RE.search(text)
    if not answer_m or not conf_m:
        raise MalformedReply("response is missing an ANSWER and/or CONFIDENCE line")
    confidence = float(conf_m.group("conf"))
    if not 0.0 <= confidence <= 1.0:
        raise MalformedReply(f"confidence {confidence} is outside [0.0, 1.0]")
    answer = answer_m.group("answer").strip()
    if not answer:
        raise MalformedReply("ANSWER is empty")
    return Reply(answer=answer, confidence=confidence)
# endregion


# region agent
@dataclass
class Turn:
    """The full result of one `ask`: the parsed reply, how it went, and what it cost."""

    reply: Reply
    ok: bool            # did the model produce a valid reply (possibly after repair)?
    attempts: int       # number of model calls made (1 = right first time)
    total_tokens: int
    cost_usd: float


class ResearchAssistant:
    """An LLM assistant that insists on structured output and repairs malformed replies once."""

    def __init__(self, client: LLMClient, *, max_repairs: int = 1) -> None:
        self.client = client
        self.max_repairs = max_repairs

    def ask(self, question: str) -> Turn:
        """Ask the model, parse its reply, and send up to `max_repairs` corrective follow-ups."""
        self.client.reset_accounting()
        messages: list[Message] = [Message.system(SYSTEM_PROMPT), Message.user(question)]

        last_text = ""
        for attempt in range(1, self.max_repairs + 2):  # 1 initial + max_repairs follow-ups
            response = self.client.complete(messages)
            last_text = response.content
            try:
                reply = parse_reply(last_text)
            except MalformedReply:
                # Feed the bad reply back and ask for a correction (the output-repair loop).
                messages.append(Message.assistant(last_text))
                messages.append(Message.user(REPAIR_PROMPT))
                continue
            return Turn(reply, ok=True, attempts=attempt,
                        total_tokens=self.client.total_usage.total_tokens,
                        cost_usd=self.client.total_cost)

        # Repairs exhausted: surface the raw text with zero confidence rather than crash.
        return Turn(Reply(answer=last_text.strip(), confidence=0.0), ok=False,
                    attempts=self.max_repairs + 1,
                    total_tokens=self.client.total_usage.total_tokens,
                    cost_usd=self.client.total_cost)
# endregion


# region run
def _default_client() -> LLMClient:
    # Talk to a real model (Gemma 4 via Ollama) when one is running; otherwise transparently fall
    # back to the offline EchoProvider so the demo still runs with no network and no install. Tests
    # inject their own deterministic ScriptedProvider client, so they never touch this path.
    return build_gemma_client()


def ask(question: str, *, client: LLMClient | None = None, max_repairs: int = 1) -> Turn:
    """Convenience entry point used by the CLI and the tests."""
    return ResearchAssistant(client or _default_client(), max_repairs=max_repairs).ask(question)
# endregion


def main() -> None:  # pragma: no cover
    import sys

    question = " ".join(sys.argv[1:]) or "what is an agent?"
    turn = ask(question)
    print(f"Q: {question}")
    print(f"A: {turn.reply.answer}")
    print(f"   confidence={turn.reply.confidence}  ok={turn.ok}  attempts={turn.attempts}  "
          f"tokens={turn.total_tokens}  cost=${turn.cost_usd:.4f}")


if __name__ == "__main__":
    main()
