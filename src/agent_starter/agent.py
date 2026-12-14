"""Builds the agent: model + instructions + tools."""

from pydantic_ai import Agent
from pydantic_ai.models import Model

from agent_starter.config import load_settings
from agent_starter.models import resolve_model
from agent_starter.prompts import load_prompt
from agent_starter.tools import TOOLS


def build_agent(model: Model | str | None = None) -> Agent[None, str]:
    """Create the agent. With no model given, it uses AGENT_MODEL from the environment."""
    if model is None:
        settings = load_settings()
        model = resolve_model(settings.model, settings)
    return Agent(model, instructions=load_prompt("system"), tools=TOOLS)
