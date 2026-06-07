# OrchestraKit · Chapter 5 — Introduction to Subagents
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""`subagent-demo` — see context isolation pay off, offline.

A parent agent must answer a question about a large source document. We compare two strategies:

  1. INLINE  : the parent reads the whole document itself -> its context balloons.
  2. SUBAGENT: a subagent reads the document in isolation and returns a short summary; only the
               summary enters the parent's context.

The demo prints the token counts so you can see the parent's context stay small.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.llm_agent import LLMAgent
from orchestrakit.core.message import Message
from orchestrakit.core.providers.scripted import ScriptedProvider
from orchestrakit.core.tokens import count_message_tokens
from orchestrakit.runtime.subagent import Subagent, merge_result


def main(argv: Sequence[str] | None = None) -> int:
    _ = list(sys.argv[1:] if argv is None else argv)

    # A large, noisy source document (simulated).
    big_source = ("Fusion power promises abundant clean energy. " * 200).strip()
    question = "In one line, what does the source claim about fusion power?"

    # --- Strategy 1: inline (the parent swallows the whole document) -----------------------
    inline_context = [
        Message.system("You answer questions about a source."),
        Message.user(f"SOURCE:\n{big_source}\n\nQUESTION: {question}"),
    ]
    inline_tokens = count_message_tokens(m.content for m in inline_context)

    # --- Strategy 2: subagent (isolated) ---------------------------------------------------
    sub_client = LLMClient(
        ScriptedProvider(["Fusion power promises abundant, clean energy."]), model="echo"
    )
    worker = LLMAgent("reader", sub_client, system_prompt="Summarize the source in one line.")
    subagent = Subagent("reader", worker, client=sub_client)
    result = subagent.run(f"SOURCE:\n{big_source}\n\nSummarize in one line.")

    parent_history = merge_result(
        [Message.system("You answer questions using subagent results.")], result
    )
    parent_context = [*parent_history, Message.user(question)]
    parent_tokens = count_message_tokens(m.content for m in parent_context)

    print("Context isolation demo")
    print("-" * 52)
    print(f"INLINE   parent context : {inline_tokens:>6} tokens  (whole document lives here)")
    print(
        f"SUBAGENT subagent window: {result.usage.prompt_tokens:>6} tokens  (isolated; discarded)"
    )
    print(f"SUBAGENT parent context : {parent_tokens:>6} tokens  (only the summary entered)")
    saved = inline_tokens - parent_tokens
    print("-" * 52)
    print(
        f"Parent context shrank by {saved} tokens ({100 * saved // max(inline_tokens,1)}% smaller)."
    )
    print(f"\nMerged into parent: {parent_history[-1].content}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
