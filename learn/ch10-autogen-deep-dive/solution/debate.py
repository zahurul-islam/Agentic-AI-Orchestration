# OrchestraKit · Chapter 10 — AutoGen Deep Dive  ·  SOLUTION
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""A **conversation-centered debate** on real AutoGen (AG2).

AutoGen's design pattern is agent-to-agent *dialogue*. We build a debate: a proposer puts forward
an approach, a critic challenges it, and a resolver weighs both into a recommendation — orchestrated
by a ``GroupChat`` + ``GroupChatManager`` speaking round-robin::

    question → [proposer] propose → [critic] critique → [resolver] resolve

The chapter's tests run the genuine AG2 GroupChat but stay deterministic and offline by giving each
agent a scripted reply via ``register_reply`` (no LLM call). Pass real ``llm_config`` to debate with
an actual model.

Run the demo:  ``python -m debate "should we migrate to a microservice architecture?"``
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

from autogen import ConversableAgent, GroupChat, GroupChatManager

ROLES = ("proposer", "critic", "resolver")


# region agents
def make_debater(name: str, instruction: str, *, script: str | None = None,
                 llm_config: Any = None) -> ConversableAgent:
    """One debater. With ``script`` it returns that fixed line (offline, deterministic); with a real
    ``llm_config`` it actually reasons. ``register_reply`` is AG2's hook for a canned response."""
    agent = ConversableAgent(
        name,
        system_message=instruction,
        llm_config=llm_config if script is None else False,
        human_input_mode="NEVER",
    )
    if script is not None:
        def _reply(recipient, messages=None, sender=None, config=None):
            return True, script
        agent.register_reply([ConversableAgent, None], _reply, position=0)
    return agent
# endregion


# region build
def build_debate(debaters: list[ConversableAgent], *, max_round: int = 12,
                 terminate_on: str = "TERMINATE") -> GroupChatManager:
    """Wire the debaters into a round-robin ``GroupChat`` with an **early-termination** condition.

    Round-robin speaker selection makes the order deterministic (proposer → critic → resolver). The
    key AutoGen lesson here is conversation *control*: rather than always running ``max_round`` turns,
    the manager's ``is_termination_msg`` ends the chat the moment a message signals a decision (it
    contains ``terminate_on``). ``max_round`` is the safety bound if no one ever terminates; the
    manager needs no LLM of its own for a round-robin chat, so ``llm_config=False``.
    """
    group_chat = GroupChat(
        agents=debaters,
        messages=[],
        max_round=max_round,
        speaker_selection_method="round_robin",
    )
    return GroupChatManager(
        groupchat=group_chat,
        llm_config=False,
        is_termination_msg=lambda m: terminate_on in (m.get("content") or ""),
    )
# endregion


# region run
def run_debate(question: str, *, scripts: dict[str, str] | None = None,
               max_round: int = 12, terminate_on: str = "TERMINATE") -> dict[str, Any]:
    """Run the debate and return the transcript plus the resolver's final recommendation.

    ``max_round`` (R, the safety budget) and ``terminate_on`` (τ, the consensus marker) are the two
    levers from §10.3 — both are passed straight through to ``build_debate`` so the budget bound is a
    first-class, reader-settable parameter.
    """
    scripts = scripts or {
        "proposer": "PROPOSE: adopt the approach, in three steps.",
        "critic": "CRITIQUE: the approach carries a migration risk and a cost.",
        # the resolver signals consensus, which ends the debate early (the termination marker)
        "resolver": "RESOLVE: adopt it, but stage the rollout to contain the risk. TERMINATE",
    }
    debaters = [make_debater(role, f"You are the {role}.", script=scripts[role]) for role in ROLES]
    manager = build_debate(debaters, max_round=max_round, terminate_on=terminate_on)

    moderator = ConversableAgent("moderator", llm_config=False, human_input_mode="NEVER")
    moderator.initiate_chat(manager, message=question)

    transcript = [(m.get("name", "?"), m.get("content", "")) for m in manager.groupchat.messages]
    resolution = next((c for name, c in reversed(transcript) if name == "resolver"), "")
    return {"transcript": transcript, "resolution": resolution}
# endregion


def main() -> None:  # pragma: no cover
    import sys

    question = " ".join(sys.argv[1:]) or "should we migrate to a microservice architecture?"
    out = run_debate(question)
    for name, content in out["transcript"]:
        print(f"  [{name}] {content}")
    print(f"\nRESOLUTION: {out['resolution']}")


if __name__ == "__main__":
    main()
