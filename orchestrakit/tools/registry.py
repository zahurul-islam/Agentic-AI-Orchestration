# OrchestraKit · Chapter 3 — Core Agent Patterns
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""ToolRegistry — the set of tools an agent is allowed to use.

The registry is the agent's *capability boundary*: an agent can only do what its registry exposes.
That makes it the natural place to enforce policy (Chapter 15 adds approval gates and audit logging
right here). It does several jobs: hold tools by name, render their specs into the prompt, and
execute a tool call *safely*.

Two execution paths share the same machinery:

- :meth:`call` keeps the legacy **string-in / string-out** contract ReAct relies on — a misbehaving
  tool returns an *error observation* instead of crashing the loop.
- :meth:`call_structured` returns a typed :class:`ToolResult` and adds two production concerns:
  a per-tool **timeout** and **idempotency keys** so retrying a side-effecting tool (email, payment,
  write) does not duplicate the effect.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from dataclasses import dataclass

from orchestrakit.tools.base import (
    Tool,
    ToolError,
    ToolExecutionError,
    ToolTimeoutError,
)


@dataclass(frozen=True, slots=True)
class ToolResult:
    """The structured outcome of a tool call.

    ``ok`` distinguishes success from failure; on failure ``error_type``/``error_message`` carry the
    typed-error details. ``from_cache`` is True when an idempotency key short-circuited the call and
    a previously stored result was returned instead of re-invoking the tool.
    """

    ok: bool
    output: str | None = None
    error_type: str | None = None
    error_message: str | None = None
    from_cache: bool = False

    def as_observation(self) -> str:
        """Render this result the way the legacy string path would (for ReAct)."""
        if self.ok:
            return self.output or ""
        return f"Error: {self.error_type}: {self.error_message}"


class IdempotencyStore:
    """An in-memory map from idempotency key to the :class:`ToolResult` it produced.

    Keys are scoped per (tool name, key) so the same key used against two different tools does not
    collide. This is the teaching/default store; a production deployment would back it with a shared
    cache (Redis, a database) so retries are deduplicated across processes.
    """

    def __init__(self) -> None:
        self._seen: dict[tuple[str, str], ToolResult] = {}

    def get(self, tool_name: str, key: str) -> ToolResult | None:
        return self._seen.get((tool_name, key))

    def put(self, tool_name: str, key: str, result: ToolResult) -> None:
        self._seen[(tool_name, key)] = result

    def __contains__(self, item: object) -> bool:
        return item in self._seen

    def __len__(self) -> int:
        return len(self._seen)


class ToolRegistry:
    def __init__(
        self,
        tools: Iterable[Tool] = (),
        *,
        idempotency_store: IdempotencyStore | None = None,
    ) -> None:
        self._tools: dict[str, Tool] = {}
        # Use `is None`, not `or`: an empty IdempotencyStore is falsy (len 0), so `or` would
        # silently discard an injected-but-empty store.
        self._idempotency = (
            idempotency_store if idempotency_store is not None else IdempotencyStore()
        )
        for t in tools:
            self.register(t)

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"tool {tool.name!r} is already registered")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def __contains__(self, name: object) -> bool:
        return name in self._tools

    def __iter__(self) -> Iterator[Tool]:
        return iter(self._tools.values())

    def __len__(self) -> int:
        return len(self._tools)

    def names(self) -> list[str]:
        return list(self._tools)

    def render_specs(self) -> str:
        """Render all tool specs as a block for the agent's system prompt."""
        if not self._tools:
            return "(no tools available)"
        return "\n".join(t.spec() for t in self._tools.values())

    # --- execution -----------------------------------------------------------------------------
    def _run_with_timeout(self, tool: Tool, action_input: str) -> str:
        """Run ``tool`` synchronously, enforcing ``timeout_s`` via a worker thread if set.

        Raises :class:`ToolTimeoutError` on expiry. Note: the abandoned thread keeps running (Python
        cannot forcibly kill a thread) — the timeout protects the *caller*, not the worker; a real
        deployment would use a cancellable subprocess. ``ToolError`` propagates unchanged; any other
        exception is wrapped as :class:`ToolExecutionError`.
        """
        if tool.timeout_s is None:
            return tool.run(action_input)
        # A short-lived worker thread runs the tool. On expiry we return to the caller WITHOUT
        # joining the runaway worker: a `with ThreadPoolExecutor(...)` block would call
        # ``shutdown(wait=True)`` on exit and block until the slow tool finished, defeating the
        # timeout entirely. ``shutdown(wait=False)`` keeps the caller's latency bounded by
        # ``timeout_s``. Python cannot kill the thread, so it keeps running in the background — the
        # timeout protects the *caller*, not the worker's resources.
        pool = ThreadPoolExecutor(max_workers=1)
        future = pool.submit(tool.run, action_input)
        try:
            result = future.result(timeout=tool.timeout_s)
        except FutureTimeoutError as e:
            pool.shutdown(wait=False, cancel_futures=True)
            raise ToolTimeoutError(
                f"tool {tool.name!r} exceeded timeout of {tool.timeout_s}s"
            ) from e
        pool.shutdown(wait=False)
        return result

    def call(self, name: str, action_input: str) -> str:
        """Execute a tool by name, returning an observation string.

        Unknown tools and tool exceptions become *observations*, not crashes — the agent reads the
        error and can recover (retry, pick a different tool, or give up gracefully). This preserves
        the legacy string-in/string-out contract ReAct depends on.
        """
        tool = self._tools.get(name)
        if tool is None:
            return (
                f"Error: unknown tool {name!r}. "
                f"Available tools: {', '.join(self._tools) or '(none)'}."
            )
        try:
            return self._run_with_timeout(tool, action_input)
        except ToolError as e:
            return f"Error running tool {name!r}: {type(e).__name__}: {e}"
        except Exception as e:
            return f"Error running tool {name!r}: {type(e).__name__}: {e}"

    def call_structured(
        self, name: str, input: str, *, idempotency_key: str | None = None
    ) -> ToolResult:
        """Execute a tool and return a typed :class:`ToolResult`.

        Adds two production concerns on top of :meth:`call`:

        - **Timeouts**: a tool with ``timeout_s`` set is abandoned after that many seconds, yielding
          ``error_type="ToolTimeoutError"``.
        - **Idempotency**: for a tool whose ``side_effect`` is not ``"read"``, supplying an
          ``idempotency_key`` makes a repeat call with the *same* key return the cached result
          (``from_cache=True``) instead of re-invoking — so a retried email/payment/write does not
          duplicate its effect. Read tools ignore the key (re-reading is harmless and may be fresher).
        """
        tool = self._tools.get(name)
        if tool is None:
            return ToolResult(
                ok=False,
                error_type="ToolError",
                error_message=(
                    f"unknown tool {name!r}. "
                    f"Available tools: {', '.join(self._tools) or '(none)'}."
                ),
            )

        use_key = idempotency_key is not None and tool.side_effect != "read"
        if use_key:
            cached = self._idempotency.get(name, idempotency_key)  # type: ignore[arg-type]
            if cached is not None:
                return ToolResult(
                    ok=cached.ok,
                    output=cached.output,
                    error_type=cached.error_type,
                    error_message=cached.error_message,
                    from_cache=True,
                )

        try:
            output = self._run_with_timeout(tool, input)
            result = ToolResult(ok=True, output=output)
        except ToolError as e:
            result = ToolResult(ok=False, error_type=type(e).__name__, error_message=str(e))
        except Exception as e:
            wrapped = ToolExecutionError(str(e))
            result = ToolResult(ok=False, error_type=type(wrapped).__name__, error_message=str(e))

        # Cache *successes* only. A failed call (timeout, execution error) is often transient,
        # and idempotency keys exist precisely so an agent can retry a failed write/external call
        # without duplicating its effect. Caching the failure would make a transient error
        # permanent — every retry under the same key would replay the cached failure forever.
        if use_key and result.ok:
            self._idempotency.put(name, idempotency_key, result)  # type: ignore[arg-type]
        return result
