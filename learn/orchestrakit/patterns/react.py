# OrchestraKit · Chapter 3 — Core Agent Patterns
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""ReAct — Reason + Act, in a loop.

ReAct (Yao et al., 2022) is the workhorse pattern for tool-using agents. The model alternates
between *reasoning* in natural language and *acting* by calling a tool, reading the tool's result
(the "observation") before reasoning again:

    Thought: I need today's exchange rate.
    Action: calculator
    Action Input: 100 * 1.08
    Observation: 108
    Thought: I now know the answer.
    Final Answer: 108 EUR

The loop is the agent. Each turn is one `perceive → reason → act` cycle from Chapter 1: we feed the
growing transcript (perceive), the model emits a thought + action (reason), and we either execute a
tool or stop (act). We keep a structured trace of every step so the run is fully observable — which
is most of what you need to debug an agent later.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.llm_agent import LLMAgent
from orchestrakit.core.message import Message
from orchestrakit.tools.registry import ToolRegistry

_SYSTEM_TEMPLATE = """You are a careful reasoning agent that solves tasks step by step.

You have access to these tools:
{tool_specs}

Use EXACTLY this format, one step at a time:

Thought: your reasoning about what to do next
Action: the tool name to use (one of: {tool_names})
Action Input: the input to the tool

After each Action you will receive:

Observation: the result of the tool

Repeat Thought/Action/Action Input/Observation as needed. When you can answer, output:

Thought: I now know the final answer
Final Answer: the answer to the original task

Begin."""


@dataclass(frozen=True, slots=True)
class ReActStep:
    """One turn of the loop, captured for observability."""

    thought: str | None = None
    action: str | None = None
    action_input: str | None = None
    observation: str | None = None
    is_final: bool = False
    final_answer: str | None = None


@dataclass(frozen=True, slots=True)
class ReActResult:
    answer: str
    steps: list[ReActStep] = field(default_factory=list)
    stopped_reason: str = "final"  # "final" | "max_steps"

    @property
    def tool_calls(self) -> int:
        return sum(1 for s in self.steps if s.action)


class ReActAgent(LLMAgent):
    """An LLM agent that solves tasks via the ReAct loop over a tool registry."""

    def __init__(
        self,
        name: str,
        client: LLMClient,
        tools: ToolRegistry,
        *,
        max_steps: int = 6,
    ) -> None:
        self.tools = tools
        self.max_steps = max_steps
        system_prompt = _SYSTEM_TEMPLATE.format(
            tool_specs=tools.render_specs(),
            tool_names=", ".join(tools.names()) or "(none)",
        )
        super().__init__(name=name, client=client, system_prompt=system_prompt)

    # --- parsing ---------------------------------------------------------------------------
    @staticmethod
    def _parse(text: str) -> ReActStep:
        thought_m = re.search(r"Thought:\s*(.+?)(?:\nAction:|\nFinal Answer:|$)", text, re.S)
        thought = thought_m.group(1).strip() if thought_m else None

        final_m = re.search(r"Final Answer:\s*(.+)", text, re.S)
        if final_m:
            return ReActStep(thought=thought, is_final=True, final_answer=final_m.group(1).strip())

        action_m = re.search(r"Action:\s*(.*)", text)
        input_m = re.search(r"Action Input:\s*(.*)", text)
        if action_m and action_m.group(1).strip():
            return ReActStep(
                thought=thought,
                action=action_m.group(1).strip(),
                action_input=input_m.group(1).strip() if input_m else "",
            )
        # Unparseable — treat the whole output as a final answer rather than loop forever.
        return ReActStep(thought=thought, is_final=True, final_answer=text.strip())

    # --- the loop --------------------------------------------------------------------------
    def run(self, task: str, history: Sequence[Message] = ()) -> ReActResult:
        messages: list[Message] = self.perceive(task, history)
        steps: list[ReActStep] = []

        for _ in range(self.max_steps):
            completion = self.client.complete(messages).content
            messages = [*messages, Message.assistant(completion, name=self.name)]
            parsed = self._parse(completion)

            if parsed.is_final:
                steps.append(parsed)
                return ReActResult(
                    answer=parsed.final_answer or "", steps=steps, stopped_reason="final"
                )

            # Execute the tool and feed the observation back in.
            observation = self.tools.call(parsed.action or "", parsed.action_input or "")
            step = ReActStep(
                thought=parsed.thought,
                action=parsed.action,
                action_input=parsed.action_input,
                observation=observation,
            )
            steps.append(step)
            messages = [*messages, Message.user(f"Observation: {observation}")]

        # Ran out of steps without a Final Answer.
        last_thought = next((s.thought for s in reversed(steps) if s.thought), None)
        return ReActResult(
            answer=last_thought or "(stopped: reached max_steps without a final answer)",
            steps=steps,
            stopped_reason="max_steps",
        )
