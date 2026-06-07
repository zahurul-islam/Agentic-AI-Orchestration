# OrchestraKit · Chapter 8 — LangGraph Deep Dive (supervisor multi-agent app)
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Application pieces for a **supervisor multi-agent system**.

This is the *application* layer for Chapter 8. OrchestraKit supplies three specialized worker
agents and a supervisor router; the reader wires them into a real ``langgraph.StateGraph``::

    User query
        ↓
    Supervisor  ──▶ web_research ──┐
        ▲   │  ──▶ rag           ──┤   (each worker reports back to the supervisor)
        │   │  ──▶ nl2sql        ──┘
        │   └─ FINISH ─▶ compose ─▶ final answer
        └───────────────┘

Every agent is a **LangGraph node**: a callable ``(state) -> partial-state-update``. Workers append
to ``findings`` (a reduced channel, so multiple workers' results merge); the supervisor sets
``next``; ``compose`` writes the final ``answer``. Everything runs offline and deterministically
when given OrchestraKit's Echo/Scripted providers, so the graph is testable without network or keys.
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Callable
from typing import Any

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.message import Message
from orchestrakit.memory.rag import Document, RAGRetriever, grounded_answer
from orchestrakit.search import offline_search

WORKERS: tuple[str, ...] = ("web_research", "rag", "nl2sql")

# A LangGraph node: reads the shared state, returns a partial update.
Node = Callable[[dict[str, Any]], dict[str, Any]]


# --- the three worker agents (each is a LangGraph node) -----------------------------------
def web_research_agent(
    client: LLMClient, *, search: Callable[[str, int], list[str]] = offline_search
) -> Node:
    """Searches the web (offline stub by default) and summarizes the hits."""

    def node(state: dict[str, Any]) -> dict[str, Any]:
        hits = search(state["query"], 3)
        msg = [
            Message.system("Summarize these web snippets into 2–3 factual bullet points."),
            Message.user("\n".join(f"- {h}" for h in hits)),
        ]
        finding = client.complete(msg).content
        return {"findings": [("web_research", finding)]}

    return node


def rag_agent(retriever: RAGRetriever, client: LLMClient) -> Node:
    """Answers from an indexed corpus via retrieval-augmented generation."""

    def node(state: dict[str, Any]) -> dict[str, Any]:
        chunks = retriever.retrieve(state["query"], k=3)
        finding = grounded_answer(client, state["query"], chunks)
        return {"findings": [("rag", finding)]}

    return node


def is_readonly_select(sql: str) -> bool:
    """True only for a single read-only ``SELECT`` statement.

    The model's SQL is **untrusted input** (a prompt-injection surface): a crafted query could
    ``DROP``/``ATTACH``/exfiltrate, or smuggle a second statement past a trailing ``;``. We reject
    anything that is not a lone ``SELECT``. This is a guardrail, not a sandbox — in production also
    run against a *read-only* connection (see ``default_db``) and prefer allow-listed query
    templates (Chapter 15).
    """
    stripped = sql.strip().rstrip(";").strip()
    if not re.match(r"(?is)^select\b", stripped):
        return False
    return ";" not in stripped  # no second statement smuggled in


def nl2sql_agent(client: LLMClient, db: sqlite3.Connection) -> Node:
    """Translates the question to SQL and runs it against a database.

    Because the SQL comes from the model it is *untrusted*: execution is gated by
    :func:`is_readonly_select` (single ``SELECT`` only) and rows are capped.
    """

    def node(state: dict[str, Any]) -> dict[str, Any]:
        sql = (
            client.complete(
                [
                    Message.system(
                        "Translate the question into ONE SQLite SELECT over table "
                        "sales(region TEXT, revenue INTEGER). Reply with SQL only, no prose."
                    ),
                    Message.user(state["query"]),
                ]
            )
            .content.strip()
            .strip("`")
            .removeprefix("sql")
            .strip()
        )
        if not is_readonly_select(sql):
            finding = f"nl2sql refused non-SELECT/multi-statement SQL: `{sql}`"
            return {"findings": [("nl2sql", finding)]}
        try:
            rows = db.execute(sql).fetchmany(100)  # cap rows from untrusted query
            finding = f"SQL `{sql}` → {rows}"
        except sqlite3.Error as exc:
            finding = f"nl2sql error on `{sql}`: {exc}"
        return {"findings": [("nl2sql", finding)]}

    return node


# --- the supervisor router (a LangGraph node) ---------------------------------------------
def make_supervisor(client: LLMClient, workers: tuple[str, ...] = WORKERS) -> Node:
    """Asks the LLM which worker to call next, or ``FINISH``. Returns ``{"next": ...}``.

    The decision is parsed leniently from the model's text: the first worker name that appears
    wins; otherwise the run finishes. (In tests, a ScriptedProvider makes this deterministic.)
    """

    def node(state: dict[str, Any]) -> dict[str, Any]:
        done = sorted({agent for agent, _ in state.get("findings", [])})
        prompt = (
            "You are a supervisor coordinating specialist agents: "
            f"{', '.join(workers)}. Agents already run: {done or 'none'}. "
            "Reply with the single NEXT agent to call, or FINISH when enough information "
            "has been gathered to answer the user."
        )
        text = client.complete(
            [Message.system(prompt), Message.user(state["query"])]
        ).content.lower()
        nxt = next((w for w in workers if w in text), "FINISH")
        return {"next": nxt, "steps": state.get("steps", 0) + 1}

    return node


def compose_answer(client: LLMClient) -> Node:
    """Writes the final answer from everything the workers found."""

    def node(state: dict[str, Any]) -> dict[str, Any]:
        findings = "\n".join(f"- [{agent}] {text}" for agent, text in state.get("findings", []))
        answer = client.complete(
            [
                Message.system(
                    "Write a concise final answer to the user's query using only the findings."
                ),
                Message.user(f"QUERY: {state['query']}\n\nFINDINGS:\n{findings}"),
            ]
        ).content
        return {"answer": answer}

    return node


# --- default demo data (a small corpus + an in-memory database) ---------------------------
def default_corpus() -> list[Document]:
    return [
        Document(
            id="kb-langgraph",
            text=(
                "LangGraph represents an agent application as a stateful graph of nodes and edges. "
                "A supervisor node uses conditional edges to route control to specialist agents and "
                "loops until it decides to finish."
            ),
        ),
        Document(
            id="kb-agents",
            text=(
                "A multi-agent system divides a task among specialists — a web researcher, a "
                "retrieval agent, a database analyst — coordinated by a supervisor that delegates "
                "and aggregates their findings."
            ),
        ),
    ]


def default_retriever() -> RAGRetriever:
    r = RAGRetriever()
    r.index(default_corpus())
    return r


def default_db() -> sqlite3.Connection:
    """Seed a tiny demo table, then hand back a connection the worker can only *read*.

    Defense in depth for the NL2SQL surface: even if a malicious statement slips past
    :func:`is_readonly_select`, a ``query_only`` connection rejects any write at the engine level.
    (In a real service you would instead open a separate ``mode=ro`` URI connection to a file DB;
    ``query_only`` is the in-memory equivalent.)
    """
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE sales (region TEXT, revenue INTEGER)")
    conn.executemany(
        "INSERT INTO sales VALUES (?, ?)",
        [("north", 120), ("south", 90), ("east", 140), ("west", 75)],
    )
    conn.commit()
    conn.execute("PRAGMA query_only = ON")  # read-only from here on
    return conn
