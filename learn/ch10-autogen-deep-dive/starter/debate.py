# OrchestraKit · Chapter 10 — AutoGen Deep Dive  ·  STARTER
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Build a **conversation-centered debate** on real AutoGen (AG2) — your turn.

AutoGen's pattern is agent-to-agent dialogue. Build a debate where a proposer proposes, a critic
challenges, and a resolver decides — orchestrated by a GroupChat speaking round-robin::

    question → [proposer] propose → [critic] critique → [resolver] resolve

The offline debater factory and the runner are provided; your job is the AutoGen orchestration —
the ``GroupChat`` and its ``GroupChatManager``.

    cd learn/ch10-autogen-deep-dive
    python3.12 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    ORK_TARGET=starter pytest tests   # red until done (bare `pytest tests` runs the solution)

Stuck? See ``../solution/debate.py``.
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


# --- provided: an offline debater (scripted reply via register_reply; no network) ----------
def make_debater(name: str, instruction: str, *, script: str | None = None,
                 llm_config: Any = None) -> ConversableAgent:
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


# ── TODO · Build the debate's group chat WITH an early-termination condition ───────────────────
def build_debate(debaters: list[ConversableAgent], *, max_round: int = 12,
                 terminate_on: str = "TERMINATE") -> GroupChatManager:
    """Wire the debaters into a round-robin GroupChat that STOPS as soon as consensus is signalled.

    Steps:
      a) create a ``GroupChat`` with ``agents=debaters``, ``messages=[]``, ``max_round=max_round``,
         and ``speaker_selection_method="round_robin"`` (so the order is deterministic)
      b) ``return GroupChatManager(groupchat=<that group chat>, llm_config=False,
             is_termination_msg=lambda m: terminate_on in (m.get("content") or ""))``
         — the ``is_termination_msg`` is the AutoGen conversation-control hook: when a message
         contains ``terminate_on``, the chat ends early instead of running all ``max_round`` turns.
    """
    # TODO a-b: build the GroupChat and wrap it in a GroupChatManager with is_termination_msg
    raise NotImplementedError("build_debate: create the GroupChat + GroupChatManager (with termination)")


def run_debate(question: str, *, scripts: dict[str, str] | None = None,
               max_round: int = 12, terminate_on: str = "TERMINATE") -> dict[str, Any]:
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


def main() -> None:  # pragma: no cover
    import sys

    question = " ".join(sys.argv[1:]) or "should we migrate to a microservice architecture?"
    out = run_debate(question)
    for name, content in out["transcript"]:
        print(f"  [{name}] {content}")
    print(f"\nRESOLUTION: {out['resolution']}")


if __name__ == "__main__":
    main()
