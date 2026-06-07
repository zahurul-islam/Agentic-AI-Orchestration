# OrchestraKit — package unit tests: runtime (jobs, circuit breaker, subagents)
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
from __future__ import annotations

import pytest

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.llm_agent import LLMAgent
from orchestrakit.core.message import Message
from orchestrakit.core.providers.scripted import ScriptedProvider
from orchestrakit.runtime.jobs import JobQueue, JobStatus
from orchestrakit.runtime.recovery import CircuitBreaker, CircuitOpenError
from orchestrakit.runtime.subagent import Subagent, SubagentResult, merge_result


# --- jobs -----------------------------------------------------------------------------------
async def test_job_queue_runs_work_to_done():
    job = await JobQueue().run(lambda: _async("result"))
    assert job.status == JobStatus.DONE and job.result == "result"


async def _async(value: str) -> str:
    return value


async def test_job_queue_captures_a_failure():
    async def boom() -> str:
        raise RuntimeError("kaboom")

    job = await JobQueue().run(boom)
    assert job.status == JobStatus.FAILED and "kaboom" in (job.error or "")


# --- circuit breaker ------------------------------------------------------------------------
def test_breaker_opens_after_consecutive_failures_and_fast_fails():
    clock = {"t": 0.0}
    breaker = CircuitBreaker(fail_max=2, cooldown=10.0, now=lambda: clock["t"])

    def fail():
        raise RuntimeError("down")

    for _ in range(2):
        with pytest.raises(RuntimeError):
            breaker.call(fail)
    assert breaker.state == "open"
    with pytest.raises(CircuitOpenError):
        breaker.call(lambda: "should not run")  # fast-fail while open


def test_breaker_half_opens_after_cooldown_then_a_success_closes_it():
    clock = {"t": 0.0}
    breaker = CircuitBreaker(fail_max=1, cooldown=10.0, now=lambda: clock["t"])
    with pytest.raises(RuntimeError):
        breaker.call(lambda: (_ for _ in ()).throw(RuntimeError("down")))
    assert breaker.state == "open"
    clock["t"] = 11.0
    assert breaker.state == "half_open"
    assert breaker.call(lambda: "ok") == "ok"  # trial call succeeds → reset
    assert breaker.state == "closed"


# --- subagents: isolation + merge -----------------------------------------------------------
def _subagent(name: str, reply: str) -> tuple[Subagent, LLMClient]:
    client = LLMClient(ScriptedProvider([reply]), model="scripted")
    worker = LLMAgent(name, client, system_prompt=f"You are {name}.")
    return Subagent(name, worker=worker, client=client), client


def test_subagent_runs_in_isolation_and_reports_its_usage():
    sub, _client = _subagent("researcher", "findings here")
    result = sub.run("do the subtask")
    assert "findings here" in result.output
    assert result.usage.total_tokens > 0  # the subagent's own measured cost


def test_merge_result_appends_only_a_compact_note():
    sub, _client = _subagent("researcher", "a long detailed finding " * 5)
    result = sub.run("task")
    history = merge_result([Message.system("lead")], result, compress=lambda t: t[:20])
    assert len(history) == 2
    note = history[-1]
    assert note.content.startswith("[subagent:researcher]")
    assert len(note.content) < len(result.output)  # compressed before entering lead context


# --- robustness contract: a bad worker cannot corrupt the parent history --------------------
def test_merge_result_rejects_empty_output_with_an_explicit_note():
    lead = Message.system("lead")
    history = [lead]
    merged = merge_result(history, SubagentResult("w", "task", "   "))
    assert len(merged) == 2 and merged[0] is lead  # new list, prior history intact
    assert merged[-1].content == "[subagent:w] (no result)"  # explicit, not a silent ""
    assert history == [lead]  # original untouched


def test_merge_result_flags_oversized_output_instead_of_appending_it():
    history = [Message.system("lead")]
    merged = merge_result(history, SubagentResult("w", "task", "x" * 100), max_chars=10)
    assert merged[-1].content == "[subagent:w] (result too large)"


def test_merge_result_survives_a_compressor_that_raises():
    def boom(_: str) -> str:
        raise RuntimeError("compressor failed")

    merged = merge_result([Message.system("lead")], SubagentResult("w", "t", "ok"), compress=boom)
    assert merged[-1].content == "[subagent:w] (malformed result)"
