# OrchestraKit · Chapter 2 — LLM Fundamentals for Agents
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""`llm-demo` — see the LLM layer work, on the free Gemma 4 model by default.

    llm-demo "Explain attention in one sentence."
    llm-demo --stream "Count to five."
    llm-demo --provider openai --model gpt-4o-mini "Hi"   # needs OPENAI_API_KEY

By default it uses **Gemma 4** via local Ollama (`ollama serve` + `ollama pull gemma4`); if no model
server is running it transparently falls back to the deterministic echo provider, so the demo always
runs. It wraps the client in an LLMAgent, runs one step, and prints the token accounting + estimated
cost so the bookkeeping is visible.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.llm_agent import LLMAgent
from orchestrakit.core.providers.echo import EchoProvider
from orchestrakit.core.providers.gemma import build_gemma_client


def _build_client(provider: str, model: str) -> LLMClient:
    if provider == "gemma":
        # Real Gemma 4 via Ollama when reachable; deterministic echo fallback otherwise.
        return build_gemma_client(model=model)
    if provider == "echo":
        return LLMClient(EchoProvider(prefix="echo:"), model=model)
    if provider == "openai":
        from orchestrakit.core.providers.openai import OpenAIProvider

        return LLMClient(OpenAIProvider(), model=model)
    raise SystemExit(f"unknown provider: {provider!r} (use 'gemma', 'echo', or 'openai')")


_DEFAULT_MODEL = {"gemma": "gemma4", "openai": "gpt-4o-mini", "echo": "echo"}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="llm-demo")
    parser.add_argument("prompt", nargs="*", default=["Explain agentic AI in one sentence."])
    parser.add_argument("--provider", default="gemma", choices=["gemma", "echo", "openai"])
    parser.add_argument("--model", default=None)
    parser.add_argument("--stream", action="store_true", help="stream tokens as they arrive")
    args = parser.parse_args(list(sys.argv[1:] if argv is None else argv))

    prompt = " ".join(args.prompt) if isinstance(args.prompt, list) else args.prompt
    model = args.model or _DEFAULT_MODEL[args.provider]

    client = _build_client(args.provider, model)
    agent = LLMAgent(name="demo", client=client, system_prompt="You are a concise assistant.")

    print(f"provider={args.provider} model={model}")
    print(f"you> {prompt}")
    if args.stream:
        print("bot> ", end="", flush=True)
        for chunk in agent.stream_step(prompt):
            if not chunk.done:
                print(chunk.delta, end="", flush=True)
        print()
    else:
        print(f"bot> {agent.step(prompt).content}")

    print(
        f"\naccounting: calls={client.call_count} "
        f"prompt_tokens={client.total_usage.prompt_tokens} "
        f"completion_tokens={client.total_usage.completion_tokens} "
        f"cost=${client.total_cost:.4f}"
    )
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
