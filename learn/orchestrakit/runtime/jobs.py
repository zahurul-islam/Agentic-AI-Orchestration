# OrchestraKit · Chapter 14 — Production Foundations
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""A job queue — submit long-running work, get an id back, poll for the result.

A research run can take many seconds; you don't want an HTTP request blocked the whole time, and you
want to scale workers independently of the API. The pattern: submit a job (returns immediately with
an id), a worker runs it, the client polls for status/result. This in-process `JobQueue` models that
contract. In production you'd back it with a real broker (Redis/RabbitMQ/SQS) and run workers in
separate processes — the *interface* (submit / get / join) stays the same, which is the point.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import Enum
from typing import Any


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


@dataclass(slots=True)
class Job:
    id: str
    status: JobStatus = JobStatus.QUEUED
    result: Any = None
    error: str | None = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "status": self.status.value,
            "result": self.result,
            "error": self.error,
        }


class JobQueue:
    """Tracks jobs and runs their coroutines. Jobs persist in `_jobs` for later polling."""

    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._tasks: dict[str, asyncio.Task] = {}

    def _new_job(self) -> Job:
        job = Job(id=uuid.uuid4().hex[:12])
        self._jobs[job.id] = job
        return job

    async def _execute(self, job: Job, factory: Callable[[], Awaitable[Any]]) -> Job:
        job.status = JobStatus.RUNNING
        try:
            job.result = await factory()
            job.status = JobStatus.DONE
        except Exception as e:
            job.status = JobStatus.FAILED
            job.error = f"{type(e).__name__}: {e}"
        return job

    async def run(self, factory: Callable[[], Awaitable[Any]]) -> Job:
        """Submit and await completion (used by sync HTTP handlers; everything in one loop)."""
        return await self._execute(self._new_job(), factory)

    def submit(self, factory: Callable[[], Awaitable[Any]]) -> str:
        """Fire-and-forget: schedule the job on the running loop and return its id immediately."""
        job = self._new_job()
        self._tasks[job.id] = asyncio.create_task(self._execute(job, factory))
        return job.id

    async def join(self, job_id: str) -> Job:
        """Await a submitted job to completion."""
        task = self._tasks.get(job_id)
        if task is not None:
            await task
        return self._jobs[job_id]

    def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)
