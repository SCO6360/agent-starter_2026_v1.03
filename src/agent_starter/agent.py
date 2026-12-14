"""Builds the agent: model + instructions + tools (+ MCP servers)."""

from typing import Any

from pydantic_ai import Agent, DeferredToolRequests
from pydantic_ai.models import Model
from pydantic_ai.toolsets import AbstractToolset

from agent_starter.config import load_settings
from agent_starter.mcp import load_mcp_toolsets
from agent_starter.models import resolve_model
from agent_starter.prompts import load_prompt
from agent_starter.tools import TOOLS

# A run ends either with the answer (str) or, when a tool needs approval, with
# the pending calls (DeferredToolRequests). See __main__.py for the approval loop.
AgentOutput = str | DeferredToolRequests


def build_agent(
    model: Model | str | None = None,
    toolsets: list[AbstractToolset[Any]] | None = None,
) -> Agent[None, AgentOutput]:
    """Create the agent.

    With no arguments it uses AGENT_MODEL, and the MCP servers in MCP_CONFIG if set.
    """
    if model is None or toolsets is None:
        settings = load_settings()
        if model is None:
            model = resolve_model(settings.model, settings)
        if toolsets is None:
            toolsets = (
                load_mcp_toolsets(settings.mcp_config, settings) if settings.mcp_config else []
            )
    return Agent(
        model,
        output_type=[str, DeferredToolRequests],
        instructions=load_prompt("system"),
        tools=TOOLS,
        toolsets=toolsets,
    )
