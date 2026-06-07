# OrchestraKit · Chapter 9 — CrewAI Deep Dive  ·  SOLUTION
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""A **role-and-task content crew** on real CrewAI.

CrewAI is opinionated and task-oriented: you describe agents by *persona* (role / goal / backstory)
and give each a *task*, then a `Crew` runs them. We build a content-production crew that works in
sequence — a writer drafts, a reviewer critiques, an editor finalizes::

    topic → [writer] draft → [reviewer] notes → [editor] final piece

The chapter's tests run the genuine CrewAI engine but stay deterministic and offline by giving each
agent a `ScriptedLLM` (a CrewAI `BaseLLM` that returns canned text instead of calling a model).
Swap in a real `crewai.LLM(model="gpt-4o-mini")` to run against an actual model.

Run the demo:  ``python -m content_crew "the future of agentic AI"``
"""

from __future__ import annotations

# --- run directly via this chapter's .venv (so `python3 solution/foo.py` just works) -----------
# This chapter uses a real third-party framework that lives in its own .venv. When executed as a
# script we re-exec under that interpreter; if it isn't set up yet we say how. Importing this module
# (the tests do) leaves __name__ != "__main__", so none of this runs during testing.
if __name__ == "__main__":
    import os as _os
    import sys as _sys
    from pathlib import Path as _Path

    _chapter = next((p for p in _Path(__file__).resolve().parents if (p / "requirements.txt").exists()), None)
    if _chapter is not None:
        _vpy = _chapter / ".venv" / "bin" / "python"
        if not _vpy.exists():
            _vpy = _chapter / ".venv" / "Scripts" / "python.exe"  # Windows
        if _vpy.exists():
            if _Path(_sys.executable).resolve() != _vpy.resolve():
                _os.execv(str(_vpy), [str(_vpy), *_sys.argv])  # replace this process with the venv one
        else:
            _sys.exit(
                f"\n[{_chapter.name}] needs its environment first — it uses a real framework.\n"
                f"  Linux/macOS:  cd {_chapter}  &&  ./setup.sh\n"
                f"  Windows:      cd {_chapter}  ;  .\\setup.ps1\n"
                f"Then re-run:    python3 {_Path(__file__).parent.name}/{_Path(__file__).name}\n"
            )
# ----------------------------------------------------------------------------------------------

from typing import Any

from crewai import Agent, Crew, Process, Task
from crewai.llms.base_llm import BaseLLM

ROLES = ("writer", "reviewer", "editor")


def _delegate(role: str, topic: str) -> str:
    """A ReAct-format manager line that delegates one unit of work to ``role``.

    CrewAI's hierarchical manager, when its LLM reports no native function-calling, drives
    the specialists through a text protocol: ``Action: Delegate work to coworker`` plus an
    ``Action Input`` JSON naming the coworker. Scripting these lines is how we make the
    offline manager *actually* route to a worker (and thus spend the extra call) rather than
    returning its first line verbatim. See §9.5 and Exercise 9.7."""
    return (
        "Thought: I should delegate this to the right specialist.\n"
        "Action: Delegate work to coworker\n"
        'Action Input: {"task": "Do your part for a piece about %s", '
        '"context": "The topic is %s.", "coworker": "%s"}' % (topic, topic, role)
    )


# region llm
class ScriptedLLM(BaseLLM):
    """A CrewAI LLM test double: returns pre-written completions instead of calling a model.

    Subclassing ``BaseLLM`` (not the network-bound ``LLM``) is CrewAI's supported extension point;
    ``call`` absorbs CrewAI's extra kwargs and hands back the next scripted line, so a whole crew
    runs deterministically with no API key and no network."""

    def __init__(self, *responses: str) -> None:
        super().__init__(model="scripted")
        self.responses = list(responses) or [""]
        self.i = 0

    def call(self, messages, **kwargs: Any) -> str:
        text = self.responses[min(self.i, len(self.responses) - 1)]
        self.i += 1  # ``i`` doubles as a call counter — handy for the cost assertion in §9.5
        return text

    def supports_function_calling(self) -> bool:
        # Reporting *no* native tool-calling forces CrewAI's manager onto its text
        # (ReAct) protocol — so a manager scripted with ``Action: Delegate work…`` lines
        # actually routes to the specialists (see ``_DELEGATE`` below), instead of
        # short-circuiting its first line into the final answer.
        return False

    def supports_stop_words(self) -> bool:
        return False

    def get_context_window_size(self) -> int:
        return 8192
# endregion


# region build
def build_content_crew(llms: dict[str, BaseLLM]) -> Crew:
    """Assemble the writer → reviewer → editor crew.

    Each agent is a *persona* (role / goal / backstory) bound to its own LLM; each task names the
    agent that performs it. ``Process.sequential`` runs the tasks in order, feeding each task's
    output to the next — so the reviewer sees the draft and the editor sees the review.
    """
    writer = Agent(role="writer", goal="Draft a short, engaging piece on the topic.",
                   backstory="An experienced technology writer.", llm=llms["writer"], verbose=False)
    reviewer = Agent(role="reviewer", goal="Critique the draft for clarity and accuracy.",
                     backstory="A meticulous editor's reviewer.", llm=llms["reviewer"], verbose=False)
    editor = Agent(role="editor", goal="Produce the final polished piece.",
                   backstory="A senior editor who ships the final copy.", llm=llms["editor"], verbose=False)

    draft = Task(description="Write a short piece about: {topic}.",
                 expected_output="A first draft.", agent=writer)
    review = Task(description="Review the draft and list concrete improvements.",
                  expected_output="Reviewer notes.", agent=reviewer, context=[draft])
    finalize = Task(description="Apply the review and produce the final piece.",
                    expected_output="The final, polished piece.", agent=editor, context=[review])

    return Crew(agents=[writer, reviewer, editor], tasks=[draft, review, finalize],
                process=Process.sequential, verbose=False)
# endregion


# region hierarchical
def build_hierarchical_crew(llms: dict[str, BaseLLM], manager_llm: BaseLLM) -> Crew:
    """The same specialists, but coordinated by a **manager** instead of a fixed pipeline.

    In ``Process.hierarchical`` you do not pre-wire task order: you give the crew a ``manager_llm``,
    and the manager decides which agent handles each task and in what order — CrewAI's answer to the
    supervisor pattern of Chapter 8. The trade-off mirrors the book's comparison: sequential is
    predictable and cheap; hierarchical is flexible but adds the manager's reasoning (and tokens)."""
    writer = Agent(role="writer", goal="Draft a short, engaging piece on the topic.",
                   backstory="An experienced technology writer.", llm=llms["writer"], verbose=False)
    reviewer = Agent(role="reviewer", goal="Critique the draft for clarity and accuracy.",
                     backstory="A meticulous editor's reviewer.", llm=llms["reviewer"], verbose=False)
    editor = Agent(role="editor", goal="Produce the final polished piece.",
                   backstory="A senior editor who ships the final copy.", llm=llms["editor"], verbose=False)

    deliver = Task(description="Produce a finished piece about: {topic}, delegating as needed.",
                   expected_output="The final, polished piece.")

    return Crew(agents=[writer, reviewer, editor], tasks=[deliver],
                process=Process.hierarchical, manager_llm=manager_llm, verbose=False)
# endregion


# region run
def run_crew(topic: str, *, llms: dict[str, BaseLLM] | None = None) -> dict[str, Any]:
    """Run the crew on ``topic`` and return the final piece plus each role's output.

    §9.8 names error-propagation as the most important practical risk: a silent empty output
    from one task corrupts everything downstream. So we *validate* before trusting the result —
    the task count must match ``ROLES`` (otherwise ``zip`` would silently misalign roles) and
    every task must have produced non-empty text."""
    llms = llms or {
        "writer": ScriptedLLM(f"A first draft about {topic}."),
        "reviewer": ScriptedLLM("Review: tighten the introduction and add an example."),
        "editor": ScriptedLLM(f"FINAL: a polished piece about {topic}."),
    }
    crew = build_content_crew(llms)
    result = crew.kickoff(inputs={"topic": topic})

    outputs = result.tasks_output
    if len(outputs) != len(ROLES):
        raise ValueError(f"expected {len(ROLES)} task outputs, got {len(outputs)}")
    by_role = {role: str(out.raw) for role, out in zip(ROLES, outputs)}
    empty = [role for role, text in by_role.items() if not text.strip()]
    if empty:
        raise ValueError(f"empty output from: {', '.join(empty)} — broken upstream task")

    calls = sum(int(getattr(llm, "i", 0)) for llm in llms.values())
    return {"final": str(result), "by_role": by_role, "calls": calls}


def run_hierarchical(topic: str, *, llms: dict[str, BaseLLM] | None = None,
                     manager_llm: BaseLLM | None = None) -> dict[str, Any]:
    """Run the same specialists under a manager (hierarchical process) and return the final piece.

    Unlike a bare ``ScriptedLLM("FINAL…")`` manager — which would return its first line as the
    answer and never touch the specialists — the default manager here is scripted to *delegate*
    to each specialist in turn (``_delegate``) before giving its ``Final Answer``. That makes the
    run genuinely hierarchical: the manager's own calls **plus** the worker calls it triggers,
    which is strictly more model calls than the sequential pipeline (Property 9.1, Exercise 9.7)."""
    llms = llms or {role: ScriptedLLM(f"{role}'s contribution about {topic}.") for role in ROLES}
    manager_llm = manager_llm or ScriptedLLM(
        _delegate("writer", topic),
        _delegate("reviewer", topic),
        _delegate("editor", topic),
        f"Thought: I now know the final answer\nFinal Answer: FINAL: a manager-coordinated piece about {topic}.",
    )
    crew = build_hierarchical_crew(llms, manager_llm)
    result = crew.kickoff(inputs={"topic": topic})

    final = str(result)
    if not final.strip():
        raise ValueError("hierarchical crew produced an empty final piece")

    worker_calls = sum(int(getattr(llm, "i", 0)) for llm in llms.values())
    manager_calls = int(getattr(manager_llm, "i", 0))
    return {
        "final": final,
        "process": str(crew.process),
        "calls": manager_calls + worker_calls,
        "manager_calls": manager_calls,
        "worker_calls": worker_calls,
    }
# endregion


def main() -> None:  # pragma: no cover
    import sys

    topic = " ".join(sys.argv[1:]) or "the future of agentic AI"
    out = run_crew(topic)
    for role in ROLES:
        print(f"  [{role}] {out['by_role'][role]}")
    print(f"\nFINAL:\n{out['final']}")


if __name__ == "__main__":
    main()
