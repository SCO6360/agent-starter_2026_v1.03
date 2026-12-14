# Security

## Deployment

See [deploy/README.md](deploy/README.md) for the recommended setup: the agent
in a locked-down container on its own VM, firewall rules enforced by the
hypervisor, and an optional TLS gateway that lets only chat requests with an
API key reach Ollama.

## Rules this template follows

- Secrets live in `.env` / `agent.env` / `gateway.env`, which git ignores.
  Never commit them.
- The agent refuses plain `http://` to a remote model or MCP server unless
  that host is listed in `INSECURE_HTTP_HOSTS` on purpose.
- Tools never `eval()` or run model output as code (see `tools/calculator.py`).
- Containers run as unprivileged users with no Linux capabilities.
- MCP tools need your approval for each call unless a server sets
  `"requireApproval": false`; `allowedTools` limits what the model sees.
- MCP servers the agent starts get only basic environment variables, and the
  agent marks its process non-dumpable so they can't read its keys from
  `/proc` either.
- `mcp.json` can only use environment variables named `MCP_...`, so a config
  copied from elsewhere can't send the agent's own keys to a server.
- Text from the model and from tools is printed with terminal control and
  invisible formatting characters made visible, so it can't fake prompts or
  disguise what you're approving.

## When adding tools

Treat everything the model produces, and everything it reads (web pages,
files, emails), as untrusted input. A tool that can fetch any URL, run
commands or read any file can be turned against you by text the model reads.
Give each tool the narrowest access that does the job, and validate its inputs.

## Reporting a vulnerability

Please open a private security advisory on GitHub rather than a public issue.
