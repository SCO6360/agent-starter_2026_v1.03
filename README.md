# agent-starter

A starting point for building AI agents in Python with
[Pydantic AI](https://ai.pydantic.dev/). Use it as a template: create a new
repo from it for each agent, then add your own tools and prompts.

It runs the same agent code against:

- **Claude** (Anthropic API)
- **Ollama** (local models)
- **LM Studio** (local models, through its OpenAI-compatible server)

You switch between them by changing one line in `.env`.

## Requirements

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) for dependencies and running commands
- One of the following:
  - an Anthropic API key
  - [Ollama](https://ollama.com/) running locally
  - [LM Studio](https://lmstudio.ai/) with its local server started

## Setup

```bash
git clone https://github.com/SCO6360/agent-starter_2026_v1.03.git
cd agent-starter_2026_v1.03
uv sync                 # creates .venv and installs dependencies
cp .env.example .env    # then edit .env
```

## Choosing a model

Set `AGENT_MODEL` in `.env` as `<provider>:<model name>`:

| Provider  | Example                                | Also set                             |
|-----------|----------------------------------------|--------------------------------------|
| Claude    | `AGENT_MODEL=anthropic:claude-opus-5-5`| `ANTHROPIC_API_KEY`                  |
| Ollama    | `AGENT_MODEL=ollama:llama3.2`          | `OLLAMA_BASE_URL` (default in file)  |
| LM Studio | `AGENT_MODEL=lmstudio:qwen3-8b`        | `LMSTUDIO_BASE_URL` (default in file)|

Local models vary a lot in how well they use tools. If an agent behaves oddly
on a small local model, try a larger one or Claude before debugging your code.

## Running

```bash
uv run agent-starter                          # chat with the agent in the terminal
uv run python examples/raw_loop.py "What is 2**20?"   # same idea, no framework (Claude only)
```

The agent ships with two example tools: the current time in any time zone,
and an exact calculator.

## Project layout

```
src/agent_starter/
    agent.py        # build_agent(): model + system prompt + tools
    models.py       # turns AGENT_MODEL into a Pydantic AI model
    config.py       # reads .env / environment variables
    __main__.py     # the terminal chat (`uv run agent-starter`)
    tools/          # functions the agent can call -- add yours to TOOLS
    prompts/        # system prompt as Markdown (system.md)
examples/
    raw_loop.py     # the same agent loop written by hand with the Anthropic SDK
tests/              # run without network or API keys
```

## Adding a tool

1. Write a function with type hints and a docstring in `src/agent_starter/tools/`.
   The model reads the docstring to decide when to call it.
2. Raise `pydantic_ai.ModelRetry("...")` for bad input; the model sees the
   message and can try again.
3. Add the function to `TOOLS` in `src/agent_starter/tools/__init__.py`.

## Using WSL

If you use WSL, keep the project on the Linux filesystem (for example
`~/projects/`), not under `/mnt/c/`. Reading the installed packages from the
Windows drive is about ten times slower; starting the agent can take a minute.

Local model servers running on Windows (Ollama, LM Studio) listen on Windows'
`localhost`, which WSL can't reach by default. Either run the server inside WSL,
or turn on "Serve on Local Network" in LM Studio and set `LMSTUDIO_BASE_URL` to
the Windows host's IP address.

## Development

```bash
uv run pytest           # run tests
uv run ruff check .     # lint
uv run ruff format .    # format
```

## License

Apache-2.0. See [LICENSE](LICENSE).
