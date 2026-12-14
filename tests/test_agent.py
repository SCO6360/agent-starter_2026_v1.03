"""Agent tests use a scripted FunctionModel: no network, no API cost."""

from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart, ToolCallPart, ToolReturnPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from agent_starter.agent import build_agent


def scripted_model(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    """First turn: call the calculator. Second turn: answer with the tool's result."""
    tool_returns = [
        part for message in messages for part in message.parts if isinstance(part, ToolReturnPart)
    ]
    if not tool_returns:
        return ModelResponse(parts=[ToolCallPart("calculate", {"expression": "6 * 7"})])
    return ModelResponse(parts=[TextPart(f"The answer is {tool_returns[-1].content}.")])


def test_agent_runs_tool_and_answers():
    result = build_agent(FunctionModel(scripted_model)).run_sync("What is 6 times 7?")
    assert result.output == "The answer is 42."


def test_agent_exposes_tools_and_system_prompt():
    seen: dict = {}

    def capture(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        seen["tools"] = {tool.name for tool in info.function_tools}
        seen["instructions"] = messages[0].instructions
        return ModelResponse(parts=[TextPart("ok")])

    build_agent(FunctionModel(capture)).run_sync("hi")
    assert seen["tools"] == {"get_current_time", "calculate"}
    assert "helpful assistant" in seen["instructions"]
