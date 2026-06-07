# OrchestraKit — package unit tests: the from-scratch reference orchestrators
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Direct tests for OrchestraKit's own orchestration engines — the from-scratch implementations the
book teaches, which the framework chapters re-express on LangGraph/CrewAI/AutoGen and so never
exercise. All offline and deterministic (echo/scripted providers, an in-memory SQLite DB)."""

from __future__ import annotations

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.providers.echo import EchoProvider
from orchestrakit.core.providers.scripted import ScriptedProvider


# --- multiagent: the supervisor + worker nodes (plain callables, no LangGraph) --------------
def test_nl2sql_worker_runs_real_sql():
    from orchestrakit.multiagent import default_db, nl2sql_agent

    client = LLMClient(
        ScriptedProvider(["SELECT region FROM sales ORDER BY revenue DESC LIMIT 1"]),
        model="scripted",
    )
    node = nl2sql_agent(client, default_db())
    update = node({"query": "top region by revenue", "findings": []})
    assert "findings" in update
    role, text = update["findings"][0]
    assert role == "nl2sql" and "east" in text.lower()  # east is the demo DB's max-revenue region


def test_rag_worker_grounds_in_the_corpus():
    from orchestrakit.multiagent import default_retriever, rag_agent

    node = rag_agent(default_retriever(), LLMClient(EchoProvider(prefix="rag:"), model="echo"))
    update = node({"query": "what is retrieval augmented generation?", "findings": []})
    assert update["findings"] and update["findings"][0][0] == "rag"


def test_supervisor_routes_and_compose_finishes():
    from orchestrakit.multiagent import compose_answer, make_supervisor

    supervisor = make_supervisor(
        LLMClient(ScriptedProvider(["web_research", "FINISH"]), model="scripted")
    )
    first = supervisor({"query": "q", "findings": [], "steps": 0})
    assert first.get("next") == "web_research"
    composed = compose_answer(LLMClient(EchoProvider(), model="echo"))(
        {"query": "q", "findings": [("web_research", "a finding")]}
    )
    assert composed.get("answer", "").strip()


# --- the from-scratch graph engine ----------------------------------------------------------
def test_state_graph_runs_a_conditional_loop_to_end():
    from orchestrakit.graph.graph import END, StateGraph

    def step(state: dict) -> dict:
        return {"n": state.get("n", 0) + 1}

    def route(state: dict) -> str:
        return "end" if state.get("n", 0) >= 3 else "step"

    graph = StateGraph()
    graph.add_node("step", step)
    graph.set_entry_point("step")
    graph.add_conditional_edges("step", route, {"step": "step", "end": END})
    app = graph.compile()
    final = app.invoke({"n": 0})
    assert final["n"] == 3  # looped until the router sent it to END


# --- research orchestrators (cover Coordinator + Swarm via the offline builders) ------------
def test_research_coordinator_runs_offline():
    from orchestrakit.runtime.research import build_research_coordinator

    coordinator = build_research_coordinator(angles=["overview", "risks"])
    result = coordinator.run_sync("the economics of fusion power")
    assert result is not None
    assert str(result).strip()  # produced a synthesized report


def test_research_swarm_controller_runs_offline():
    from orchestrakit.runtime.research import build_research_swarm_controller

    controller = build_research_swarm_controller(swarm_size=3)
    result = controller.run("should we adopt microservices?")
    assert result is not None


# --- the from-scratch MCP server (JSON-RPC handler) -----------------------------------------
def _mcp_server():
    from orchestrakit.protocols.mcp import MCPServer
    from orchestrakit.tools import ToolRegistry, default_tools

    return MCPServer(ToolRegistry(default_tools()))


def test_mcp_initialize_handshake():
    resp = _mcp_server().handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert resp["id"] == 1 and "result" in resp


def test_mcp_tools_list_and_call():
    server = _mcp_server()
    listed = server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    names = [t["name"] for t in listed["result"]["tools"]]
    assert "calculator" in names
    called = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "calculator", "arguments": {"input": "2 * (3 + 4)"}},
        }
    )
    assert "14" in str(called["result"])


def test_mcp_unknown_method_returns_method_not_found():
    from orchestrakit.protocols.mcp import METHOD_NOT_FOUND

    resp = _mcp_server().handle({"jsonrpc": "2.0", "id": 4, "method": "no/such", "params": {}})
    assert resp["error"]["code"] == METHOD_NOT_FOUND


# --- the from-scratch A2A server (agent-to-agent task delegation) ---------------------------
def _a2a_server():
    from orchestrakit.protocols.a2a import A2AServer, AgentCard, AgentSkill

    card = AgentCard(
        name="echo-agent",
        description="Echoes the task text.",
        url="http://localhost/a2a",
        skills=[AgentSkill(id="echo", name="Echo", description="Echo the input")],
    )
    return A2AServer(card, handler=lambda text: f"handled: {text}")


def test_a2a_exposes_an_agent_card():
    card = _a2a_server().agent_card()
    assert card["name"] == "echo-agent"
    assert card["skills"][0]["id"] == "echo"


def test_a2a_message_send_runs_the_handler_and_returns_a_task():
    server = _a2a_server()
    resp = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "message/send",
            "params": {"message": {"parts": [{"kind": "text", "text": "do the thing"}]}},
        }
    )
    task = resp["result"]
    assert task["kind"] == "task"
    assert "handled: do the thing" in str(task)


def test_a2a_tasks_get_retrieves_a_created_task():
    server = _a2a_server()
    created = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "message/send",
            "params": {"id": "t-1", "message": {"parts": [{"kind": "text", "text": "x"}]}},
        }
    )["result"]
    got = server.handle(
        {"jsonrpc": "2.0", "id": 2, "method": "tasks/get", "params": {"id": created["id"]}}
    )
    assert got["result"]["id"] == created["id"]


def test_a2a_unknown_method_errors():
    from orchestrakit.protocols.a2a import METHOD_NOT_FOUND

    resp = _a2a_server().handle({"jsonrpc": "2.0", "id": 9, "method": "no/such", "params": {}})
    assert resp["error"]["code"] == METHOD_NOT_FOUND


def test_a2a_cancel_after_complete_is_rejected():
    # Def 11.4: terminal states admit no outgoing transition. The synchronous message/send path
    # drives every task to `completed`, so cancelling it must error rather than mutate it.
    from orchestrakit.protocols.a2a import TASK_NOT_CANCELABLE

    server = _a2a_server()
    created = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "message/send",
            "params": {"id": "t-1", "message": {"parts": [{"kind": "text", "text": "x"}]}},
        }
    )["result"]
    assert created["status"]["state"] == "completed"
    resp = server.handle(
        {"jsonrpc": "2.0", "id": 2, "method": "tasks/cancel", "params": {"id": created["id"]}}
    )
    assert resp["error"]["code"] == TASK_NOT_CANCELABLE
    # The stored task is untouched — still completed, not canceled.
    got = server.handle(
        {"jsonrpc": "2.0", "id": 3, "method": "tasks/get", "params": {"id": created["id"]}}
    )
    assert got["result"]["status"]["state"] == "completed"


def test_a2a_legacy_send_task_shim_matches_new_path():
    # The chapter sells send_task() as a one-line migration: a legacy {"type":"text"} payload must
    # produce the same result artifact as the current message/send path.
    server = _a2a_server()
    legacy = server.send_task(
        {"id": "legacy-1", "message": {"role": "user", "parts": [{"type": "text", "text": "hi"}]}}
    )
    assert legacy["status"]["state"] == "completed"
    assert "handled: hi" in str(legacy)


def test_a2a_guarded_server_enforces_bearer_and_rate_limit():
    from orchestrakit.governance.limits import RateLimiter
    from orchestrakit.protocols.a2a import (
        RATE_LIMITED,
        UNAUTHORIZED,
        GuardedA2AServer,
    )

    req = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "message/send",
        "params": {"message": {"parts": [{"kind": "text", "text": "do it"}]}},
    }
    guarded = GuardedA2AServer(
        _a2a_server(), tokens={"s3cret"}, limiter=RateLimiter(limit=1, window=60.0)
    )
    # Missing/invalid token never reaches the handler.
    assert guarded.handle(req, token=None)["error"]["code"] == UNAUTHORIZED
    assert guarded.handle(req, token="wrong")["error"]["code"] == UNAUTHORIZED
    # First valid call passes; second trips the rate cap.
    ok = guarded.handle(req, token="s3cret")
    assert "handled: do it" in str(ok["result"])
    assert guarded.handle(req, token="s3cret")["error"]["code"] == RATE_LIMITED
    # The Agent Card stays public (discovery is unauthenticated).
    assert guarded.agent_card()["name"] == "echo-agent"
