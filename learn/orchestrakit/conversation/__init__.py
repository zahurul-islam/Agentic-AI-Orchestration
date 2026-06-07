# OrchestraKit · Chapter 10 — AutoGen Deep Dive
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""A from-scratch implementation of AutoGen's model: agents conversing over a shared transcript."""

from __future__ import annotations

from orchestrakit.conversation.group_chat import (
    ConversableAgent,
    ConversationResult,
    GroupChat,
    round_robin,
)

__all__ = ["ConversableAgent", "ConversationResult", "GroupChat", "round_robin"]
