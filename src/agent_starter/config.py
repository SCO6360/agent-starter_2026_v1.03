"""Settings read from environment variables (and from a .env file, if present)."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

DEFAULT_MODEL = "anthropic:claude-opus-5-5"
DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434/v1"
DEFAULT_LMSTUDIO_BASE_URL = "http://localhost:1234/v1"


@dataclass(frozen=True)
class ServerSettings:
    """How to reach a self-hosted model server (Ollama or LM Studio)."""

    base_url: str
    api_key: str | None = None  # sent as "Authorization: Bearer <key>"
    ca_cert: str | None = None  # path to a CA certificate for a private TLS gateway


@dataclass(frozen=True)
class Settings:
    model: str
    ollama: ServerSettings
    lmstudio: ServerSettings
    # Remote hosts that may be reached over plain http:// (model servers and MCP servers).
    insecure_http_hosts: frozenset[str] = field(default_factory=frozenset)
    mcp_config: str | None = None  # path to an mcpServers JSON file


def _env(name: str) -> str | None:
    return os.getenv(name) or None


def _host_list(value: str | None) -> frozenset[str]:
    hosts = (host.strip().strip("[]").lower() for host in (value or "").split(","))
    return frozenset(host for host in hosts if host)


def load_settings() -> Settings:
    """Load settings. Real environment variables take precedence over .env.

    Only a .env in the current directory is read (not one in a parent
    directory), so run the agent from the project folder.
    """
    env_file = Path.cwd() / ".env"
    if env_file.is_file():
        load_dotenv(env_file)
    return Settings(
        model=_env("AGENT_MODEL") or DEFAULT_MODEL,
        ollama=ServerSettings(
            base_url=_env("OLLAMA_BASE_URL") or DEFAULT_OLLAMA_BASE_URL,
            api_key=_env("OLLAMA_API_KEY"),
            ca_cert=_env("OLLAMA_CA_CERT"),
        ),
        lmstudio=ServerSettings(
            base_url=_env("LMSTUDIO_BASE_URL") or DEFAULT_LMSTUDIO_BASE_URL,
            api_key=_env("LMSTUDIO_API_KEY"),
            ca_cert=_env("LMSTUDIO_CA_CERT"),
        ),
        insecure_http_hosts=_host_list(_env("INSECURE_HTTP_HOSTS")),
        mcp_config=_env("MCP_CONFIG"),
    )
