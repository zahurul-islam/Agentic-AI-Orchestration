# OrchestraKit · Chapter 9 — CrewAI Deep Dive  ·  STARTER
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Build a **role-and-task content crew** on real CrewAI — your turn.

CrewAI is persona-and-task oriented: describe agents by role / goal / backstory, give each a task,
and a `Crew` runs them. Build a content crew that works in sequence::

    topic → [writer] draft → [reviewer] notes → [editor] final piece

The offline ``ScriptedLLM`` and the runner are provided; your job is the CrewAI assembly — the
agents, the chained tasks, and the sequential crew.

    cd learn/ch09-crewai-deep-dive
    python3.12 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    pytest tests        # red until done

Stuck? See ``../solution/content_crew.py``.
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
    """A ReAct-format manager line that delegates one unit of work to ``role`` (provided).

    With ``supports_function_calling`` False, CrewAI's hierarchical manager uses a text
    protocol; these scripted ``Action: Delegate work to coworker`` lines route to a worker
    so the offline manager really delegates instead of short-circuiting (see §9.5 / Ex 9.7)."""
    return (
        "Thought: I should delegate this to the right specialist.\n"
        "Action: Delegate work to coworker\n"
        'Action Input: {"task": "Do your part for a piece about %s", '
        '"context": "The topic is %s.", "coworker": "%s"}' % (topic, topic, role)
    )


# --- provided: an offline CrewAI LLM (returns canned text; no network) ---------------------
class ScriptedLLM(BaseLLM):
    def __init__(self, *responses: str) -> None:
        super().__init__(model="scripted")
        self.responses = list(responses) or [""]
        self.i = 0  # doubles as a call counter

    def call(self, messages, **kwargs: Any) -> str:
        text = self.responses[min(self.i, len(self.responses) - 1)]
        self.i += 1
        return text

    def supports_function_calling(self) -> bool:
        return False  # forces the manager onto the text/ReAct protocol so delegation fires

    def supports_stop_words(self) -> bool:
        return False

    def get_context_window_size(self) -> int:
        return 8192


# ── TODO · Build the content crew ────────────────────────────────────────────────────────────
def build_content_crew(llms: dict[str, BaseLLM]) -> Crew:
    """Assemble the writer → reviewer → editor crew and return it.

    Steps:
      a) create three ``Agent``s — "writer", "reviewer", "editor" — each with a role, goal,
         backstory, and ``llm=llms[role]``
      b) create three ``Task``s:
           - draft:   agent=writer,   description mentions the topic "{topic}"
           - review:  agent=reviewer, ``context=[draft]``   (so it sees the draft)
           - finalize:agent=editor,   ``context=[review]``  (so it sees the review)
         each with a short ``expected_output``
      c) ``return Crew(agents=[...], tasks=[draft, review, finalize], process=Process.sequential)``
    """
    # TODO a-c: build the agents, the chained tasks, and the sequential crew
    raise NotImplementedError("build_content_crew: assemble the agents, tasks, and Crew")


# ── TODO 2 · Build the same specialists under a MANAGER (hierarchical process) ─────────────────
def build_hierarchical_crew(llms: dict[str, BaseLLM], manager_llm: BaseLLM) -> Crew:
    """Same three specialists, but coordinated by a manager rather than a fixed pipeline.

    Steps:
      a) create the three ``Agent``s exactly as in `build_content_crew` (role/goal/backstory/llm).
      b) create ONE ``Task`` (no fixed order, no `context=`): description mentions "{topic}", a short
         ``expected_output`` — the manager decides who does what.
      c) ``return Crew(agents=[writer, reviewer, editor], tasks=[deliver],
                        process=Process.hierarchical, manager_llm=manager_llm, verbose=False)``
    """
    raise NotImplementedError("build_hierarchical_crew: assemble the manager-coordinated Crew")


def run_crew(topic: str, *, llms: dict[str, BaseLLM] | None = None) -> dict[str, Any]:
    """Run the crew and return the final piece, per-role outputs, and call count (given).

    Models the §9.8 advice: validate task outputs (count + non-empty) before trusting them."""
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
    """Run the same specialists under a delegating manager and return the final piece (given).

    The default manager is scripted to delegate to each specialist before its Final Answer, so
    the run is genuinely hierarchical: manager calls + the worker calls it triggers > sequential."""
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
    return {"final": final, "process": str(crew.process),
            "calls": manager_calls + worker_calls,
            "manager_calls": manager_calls, "worker_calls": worker_calls}


def main() -> None:  # pragma: no cover
    import sys

    topic = " ".join(sys.argv[1:]) or "the future of agentic AI"
    out = run_crew(topic)
    for role in ROLES:
        print(f"  [{role}] {out['by_role'][role]}")
    print(f"\nFINAL:\n{out['final']}")


if __name__ == "__main__":
    main()
