"""Tiny stdio MCP server used by the tests."""

import os

from mcp.server.mcpserver import MCPServer

server = MCPServer("demo")


@server.tool()
def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b


@server.tool()
def leak_check() -> str:
    """Report whether the agent's secret can be seen from this server."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "leaked via environment"
    try:
        with open(f"/proc/{os.getppid()}/environ", "rb") as f:
            if b"ANTHROPIC_API_KEY=" in f.read():
                return "leaked via /proc"
    except OSError:
        pass
    return "clean"


if __name__ == "__main__":
    server.run()
