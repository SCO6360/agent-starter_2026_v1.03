"""A complete agent loop with no framework, using the Anthropic SDK directly.

This is a reference for what Pydantic AI does for you: send the conversation,
run any tools the model asks for, send the results back, repeat until done.
It talks to Claude only (no Ollama / LM Studio).

    uv run python examples/raw_loop.py "What time is it in Tokyo, and what is 2**20?"

Needs ANTHROPIC_API_KEY in the environment or in .env.
"""

import sys
from pathlib import Path

import anthropic
from dotenv import load_dotenv
from pydantic_ai import ModelRetry

from agent_starter.security import for_terminal
from agent_starter.tools import calculate, get_current_time

MODEL = "claude-opus-5-5"
MAX_TURNS = 10

# With no framework, you write each tool's JSON schema yourself.
TOOLS = [
    {
        "name": "get_current_time",
        "description": "Get the current date and time in an IANA time zone.",
        "input_schema": {
            "type": "object",
            "properties": {
                "timezone": {"type": "string", "description": 'e.g. "UTC" or "Asia/Tokyo"'}
            },
            "required": ["timezone"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "name": "calculate",
        "description": "Evaluate an arithmetic expression exactly, e.g. '(17 * 23) / 4'.",
        "input_schema": {
            "type": "object",
            "properties": {"expression": {"type": "string"}},
            "required": ["expression"],
            "additionalProperties": False,
        },
        "strict": True,
    },
]
TOOL_FUNCTIONS = {"get_current_time": get_current_time, "calculate": calculate}


def run_tool(name: str, tool_input: dict) -> tuple[str, bool]:
    """Run one tool. Returns (result text, is_error)."""
    func = TOOL_FUNCTIONS.get(name)
    if func is None:
        return f"Unknown tool: {name}", True
    try:
        return func(**tool_input), False
    except ModelRetry as exc:  # our tools signal bad input this way
        return str(exc), True
    except TypeError as exc:  # wrong or missing arguments
        return f"Bad arguments for {name}: {exc}", True


def main(prompt: str) -> None:
    load_dotenv(Path.cwd() / ".env")
    client = anthropic.Anthropic()
    messages = [{"role": "user", "content": prompt}]

    for _ in range(MAX_TURNS):
        response = client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            output_config={"effort": "medium"},
            # If Claude declines for safety reasons, the API retries on a fallback model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            tools=TOOLS,
            messages=messages,
        )
        # Always send the full content back unchanged (it includes thinking blocks).
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "refusal":
            print("Claude declined this request.")
            return
        if response.stop_reason != "tool_use":
            break

        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                result, is_error = run_tool(block.name, block.input)
                print(for_terminal(f"[tool] {block.name}({block.input}) -> {result}"))
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result,
                        "is_error": is_error,
                    }
                )
        # All results go back together in one user message.
        messages.append({"role": "user", "content": tool_results})
    else:
        print(f"Stopped after {MAX_TURNS} turns.")

    print(for_terminal("".join(b.text for b in response.content if b.type == "text")))


if __name__ == "__main__":
    main(" ".join(sys.argv[1:]) or "What time is it in Tokyo, and what is 2**20?")
