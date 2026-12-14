"""Tools the agent can call.

To add a tool: write a plain function with type hints and a docstring (the
model reads both), then add it to TOOLS. Raise pydantic_ai.ModelRetry to tell
the model its input was bad so it can try again.
"""

from agent_starter.tools.calculator import calculate
from agent_starter.tools.clock import get_current_time

TOOLS = [get_current_time, calculate]

__all__ = ["TOOLS", "calculate", "get_current_time"]
