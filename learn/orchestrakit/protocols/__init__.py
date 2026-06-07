# OrchestraKit · Chapter 11 — Agent Protocols: MCP & A2A
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Agent protocols: MCP (tools) and A2A (agent-to-agent collaboration), from scratch."""

from __future__ import annotations

from orchestrakit.protocols.a2a import (
    A2A_PROTOCOL_VERSION,
    A2AServer,
    AgentCard,
    AgentSkill,
)
from orchestrakit.protocols.mcp import (
    DEFAULT_PROTOCOL_VERSION as MCP_PROTOCOL_VERSION,
)
from orchestrakit.protocols.mcp import MCPServer

__all__ = [
    "A2A_PROTOCOL_VERSION",
    "MCP_PROTOCOL_VERSION",
    "A2AServer",
    "AgentCard",
    "AgentSkill",
    "MCPServer",
]
