"""Give the agent tools from MCP servers listed in a JSON file (MCP_CONFIG).

The file uses the same "mcpServers" format as Claude Desktop and Claude Code,
so a config can be shared. Three optional keys are our own (other clients
ignore them):

    "allowedTools":    ["search"]       only these tools reach the model
    "requireApproval": false            don't ask before each call (default: ask)
    "caCert":          "/path/ca.crt"   trust this CA for an https:// server

Example (see mcp.example.json):

    {
      "mcpServers": {
        "docs": {
          "url": "https://mcp.example.com/mcp",
          "headers": {"Authorization": "Bearer ${MCP_DOCS_TOKEN}"},
          "allowedTools": ["search"]
        },
        "time": {"command": "uvx", "args": ["mcp-server-time"], "requireApproval": false}
      }
    }

"${MCP_NAME}" and "${MCP_NAME:-default}" are replaced from the environment, so
tokens stay in .env instead of the config file. Only variables whose names
start with MCP_ can be used: a config copied from somewhere else can't send
ANTHROPIC_API_KEY or other secrets to a server.

A server started with "command" runs as a child process. It gets only basic
variables (PATH, HOME, ...) plus its own "env", and the agent marks itself
non-dumpable first so the child can't read the agent's keys from /proc.
"""

import json
import os
import re
from pathlib import Path
from typing import Any

from pydantic_ai.mcp import MCPToolset, StdioTransport
from pydantic_ai.toolsets import AbstractToolset

from agent_starter.config import Settings
from agent_starter.models import check_server_url
from agent_starter.security import make_non_dumpable

_ENV_VAR = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}")


def load_mcp_toolsets(path: str | Path, settings: Settings) -> list[AbstractToolset[Any]]:
    """Build one toolset per server in the config file."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Can't read MCP config {path}: {exc}") from exc
    servers = data.get("mcpServers") if isinstance(data, dict) else None
    if not isinstance(servers, dict):
        raise ValueError(f"MCP config {path} must contain an 'mcpServers' object")
    enabled = {
        name: server
        for name, server in servers.items()
        if not (isinstance(server, dict) and server.get("disabled"))
    }
    if any(isinstance(server, dict) and "command" in server for server in enabled.values()):
        make_non_dumpable()  # local servers run as our user; keep them out of /proc/<our pid>
    return [_build_toolset(name, _expand_env(server), settings) for name, server in enabled.items()]


def _build_toolset(name: str, server: Any, settings: Settings) -> AbstractToolset[Any]:
    if not isinstance(server, dict):
        raise ValueError(f"MCP server {name!r}: expected an object")

    toolset: AbstractToolset[Any]
    if "command" in server:
        transport = StdioTransport(
            command=server["command"],
            args=[str(arg) for arg in server.get("args") or []],
            env=server.get("env"),
            cwd=server.get("cwd"),
        )
        toolset = MCPToolset(transport, id=name)
    elif "url" in server:
        check_server_url(f"MCP server {name!r} url", server["url"], settings.insecure_http_hosts)
        toolset = MCPToolset(
            server["url"],
            id=name,
            headers=server.get("headers"),
            verify=server.get("caCert") or None,
        )
    else:
        raise ValueError(f"MCP server {name!r} needs either 'command' or 'url'")

    allowed = server.get("allowedTools")
    if allowed is not None:
        if not isinstance(allowed, list) or not all(isinstance(tool, str) for tool in allowed):
            raise ValueError(f"MCP server {name!r}: 'allowedTools' must be a list of tool names")
        allowed_names = set(allowed)
        toolset = toolset.filtered(lambda ctx, tool_def: tool_def.name in allowed_names)

    # Tool names become "<server>_<tool>", so two servers can't clash.
    toolset = toolset.prefixed(name)

    if server.get("requireApproval", True):
        toolset = toolset.approval_required()
    return toolset


def _expand_env(value: Any) -> Any:
    if isinstance(value, str):
        return _ENV_VAR.sub(_env_value, value)
    if isinstance(value, list):
        return [_expand_env(item) for item in value]
    if isinstance(value, dict):
        return {key: _expand_env(item) for key, item in value.items()}
    return value


def _env_value(match: re.Match[str]) -> str:
    name, default = match.group(1), match.group(2)
    if not name.startswith("MCP_"):
        raise ValueError(
            f"MCP config uses ${{{name}}}: only variables starting with MCP_ can be used, "
            "so the config can't read the agent's own secrets"
        )
    if name in os.environ:
        return os.environ[name]
    if default is not None:
        return default
    raise ValueError(f"MCP config uses ${{{name}}}, but {name} is not set")
