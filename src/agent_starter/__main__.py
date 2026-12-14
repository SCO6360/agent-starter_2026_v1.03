"""Chat with the agent in the terminal: `uv run agent-starter`."""

import json
import sys

from pydantic_ai import DeferredToolRequests, DeferredToolResults, ToolDenied
from pydantic_ai.exceptions import UserError

from agent_starter.agent import build_agent
from agent_starter.config import load_settings
from agent_starter.security import for_terminal, make_non_dumpable


def ask_approvals(requests: DeferredToolRequests) -> DeferredToolResults:
    """Ask the user about each tool call that needs approval."""
    results = DeferredToolResults()
    for call in requests.approvals:
        name = for_terminal(call.tool_name)
        args = for_terminal(json.dumps(call.args_as_dict(), ensure_ascii=False))
        answer = input(f"approve> {name}({args}) - run it? [y/N] ").strip().lower()
        if answer in {"y", "yes"}:
            results.approvals[call.tool_call_id] = True
        else:
            results.approvals[call.tool_call_id] = ToolDenied("The user declined this tool call.")
    return results


def main() -> None:
    make_non_dumpable()  # before anything else, so MCP servers can't read our API keys
    try:
        settings = load_settings()
        agent = build_agent()
    except (UserError, ValueError) as exc:  # bad AGENT_MODEL, missing API key, bad MCP config...
        sys.exit(f"Configuration error: {exc}")
    history = []
    mcp_note = f", MCP servers from {settings.mcp_config}" if settings.mcp_config else ""
    print(f"Model: {settings.model}{mcp_note}  (type 'exit' to quit)")

    while True:
        try:
            user_input = input("\nyou> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit"}:
            break

        try:
            result = agent.run_sync(user_input, message_history=history)
            # Tools that need approval pause the run; ask, then continue it.
            while isinstance(result.output, DeferredToolRequests):
                result = agent.run_sync(
                    message_history=result.all_messages(),
                    deferred_tool_results=ask_approvals(result.output),
                )
        except (EOFError, KeyboardInterrupt):
            print()
            break
        except Exception as exc:  # keep the chat alive on network/model/tool errors
            print(f"error> {for_terminal(f'{type(exc).__name__}: {exc}')}")
            continue

        print(f"agent> {for_terminal(result.output)}")
        history = result.all_messages()


if __name__ == "__main__":
    main()
