"""Chat with the agent in the terminal: `uv run agent-starter`."""

import sys

from pydantic_ai.exceptions import UserError

from agent_starter.agent import build_agent
from agent_starter.config import load_settings


def main() -> None:
    try:
        agent = build_agent()
    except (UserError, ValueError) as exc:  # bad AGENT_MODEL, missing API key, ...
        sys.exit(f"Configuration error: {exc}")
    history = []
    print(f"Model: {load_settings().model}  (type 'exit' to quit)")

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
        except Exception as exc:  # keep the chat alive on network/model errors
            print(f"error> {type(exc).__name__}: {exc}")
            continue

        print(f"agent> {result.output}")
        history = result.all_messages()


if __name__ == "__main__":
    main()
