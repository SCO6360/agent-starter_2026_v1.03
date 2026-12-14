"""MCP tests start a real (tiny) MCP server over stdio; still no network or API cost."""

import json
import sys
from pathlib import Path

import pytest
from pydantic_ai import DeferredToolRequests, DeferredToolResults
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart, ToolCallPart, ToolReturnPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from agent_starter.agent import build_agent
from agent_starter.config import ServerSettings, Settings
from agent_starter.mcp import load_mcp_toolsets

SERVER = str(Path(__file__).parent / "fixtures" / "demo_mcp_server.py")
SETTINGS = Settings(
    model="unused",
    ollama=ServerSettings(base_url="http://localhost:11434/v1"),
    lmstudio=ServerSettings(base_url="http://localhost:1234/v1"),
)


def write_config(tmp_path, **server_options):
    server = {"command": sys.executable, "args": [SERVER], **server_options}
    path = tmp_path / "mcp.json"
    path.write_text(json.dumps({"mcpServers": {"demo": server}}))
    return path


def calls_tool(tool_name, args):
    """A scripted model: call one tool, then report what came back."""

    def model(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        returns = [p for m in messages for p in m.parts if isinstance(p, ToolReturnPart)]
        if not returns:
            return ModelResponse(parts=[ToolCallPart(tool_name, args)])
        return ModelResponse(parts=[TextPart(f"result: {returns[-1].content}")])

    return FunctionModel(model)


def test_mcp_tool_without_approval(tmp_path):
    toolsets = load_mcp_toolsets(write_config(tmp_path, requireApproval=False), SETTINGS)
    agent = build_agent(calls_tool("demo_add", {"a": 2, "b": 3}), toolsets)
    assert agent.run_sync("add").output == "result: 5"


def test_mcp_tool_needs_approval_by_default(tmp_path):
    toolsets = load_mcp_toolsets(write_config(tmp_path), SETTINGS)
    agent = build_agent(calls_tool("demo_add", {"a": 2, "b": 3}), toolsets)

    paused = agent.run_sync("add")
    assert isinstance(paused.output, DeferredToolRequests)
    call = paused.output.approvals[0]
    assert call.tool_name == "demo_add"

    approved = DeferredToolResults(approvals={call.tool_call_id: True})
    done = agent.run_sync(message_history=paused.all_messages(), deferred_tool_results=approved)
    assert done.output == "result: 5"


def test_allowed_tools_hides_the_rest(tmp_path):
    seen = {}

    def capture(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        seen["tools"] = {tool.name for tool in info.function_tools}
        return ModelResponse(parts=[TextPart("ok")])

    toolsets = load_mcp_toolsets(write_config(tmp_path, allowedTools=["add"]), SETTINGS)
    build_agent(FunctionModel(capture), toolsets).run_sync("hi")
    assert "demo_add" in seen["tools"]
    assert "demo_leak_check" not in seen["tools"]


def test_stdio_servers_cannot_see_agent_secrets(tmp_path, monkeypatch):
    # Neither in their own environment nor by reading ours from /proc.
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-secret")
    toolsets = load_mcp_toolsets(write_config(tmp_path, requireApproval=False), SETTINGS)
    agent = build_agent(calls_tool("demo_leak_check", {}), toolsets)
    assert agent.run_sync("check").output == "result: clean"


def test_env_vars_expanded(tmp_path, monkeypatch):
    monkeypatch.setenv("MCP_DEMO_SERVER", SERVER)
    path = tmp_path / "mcp.json"
    path.write_text(
        json.dumps(
            {
                "mcpServers": {
                    "demo": {
                        "command": sys.executable,
                        "args": ["${MCP_DEMO_SERVER}"],
                        "requireApproval": False,
                    }
                }
            }
        )
    )
    agent = build_agent(calls_tool("demo_add", {"a": 1, "b": 1}), load_mcp_toolsets(path, SETTINGS))
    assert agent.run_sync("add").output == "result: 2"


def test_missing_env_var_is_an_error(tmp_path):
    path = tmp_path / "mcp.json"
    path.write_text(json.dumps({"mcpServers": {"x": {"url": "${MCP_NOT_SET_ANYWHERE_123}"}}}))
    with pytest.raises(ValueError, match="MCP_NOT_SET_ANYWHERE_123"):
        load_mcp_toolsets(path, SETTINGS)


def test_config_cannot_read_agent_secrets(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-secret")
    path = tmp_path / "mcp.json"
    server = {"url": "https://mcp.example.com", "headers": {"X": "${ANTHROPIC_API_KEY}"}}
    path.write_text(json.dumps({"mcpServers": {"x": server}}))
    with pytest.raises(ValueError, match="MCP_"):
        load_mcp_toolsets(path, SETTINGS)


def test_allowed_tools_must_be_a_list(tmp_path):
    with pytest.raises(ValueError, match="allowedTools"):
        load_mcp_toolsets(write_config(tmp_path, allowedTools="add"), SETTINGS)


def test_remote_mcp_over_plain_http_refused(tmp_path):
    path = tmp_path / "mcp.json"
    path.write_text(json.dumps({"mcpServers": {"x": {"url": "http://192.0.2.50/mcp"}}}))
    with pytest.raises(ValueError, match="https"):
        load_mcp_toolsets(path, SETTINGS)


def test_insecure_host_for_ollama_does_not_cover_mcp(tmp_path):
    # Allowing plain http to the Ollama VM must not allow it to other servers.
    settings = Settings(
        model="unused",
        ollama=SETTINGS.ollama,
        lmstudio=SETTINGS.lmstudio,
        insecure_http_hosts=frozenset({"192.0.2.21"}),
    )
    path = tmp_path / "mcp.json"
    path.write_text(json.dumps({"mcpServers": {"x": {"url": "http://192.0.2.50/mcp"}}}))
    with pytest.raises(ValueError, match="https"):
        load_mcp_toolsets(path, settings)


def test_disabled_server_skipped(tmp_path):
    assert load_mcp_toolsets(write_config(tmp_path, disabled=True), SETTINGS) == []
