"""Turn an AGENT_MODEL string like "ollama:llama3.2" into a Pydantic AI model."""

import ssl
from urllib.parse import urlsplit

import httpx2
from pydantic_ai.models import Model
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.ollama import OllamaProvider
from pydantic_ai.providers.openai import OpenAIProvider

from agent_starter.config import ServerSettings, Settings

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def resolve_model(spec: str, settings: Settings) -> Model | str:
    """Return something Pydantic AI's Agent accepts as a model.

    - "lmstudio:<name>"  -> LM Studio's OpenAI-compatible server (our own prefix)
    - "ollama:<name>"    -> Ollama (directly, or through the TLS gateway in deploy/)
    - anything else      -> passed through to Pydantic AI unchanged,
                            e.g. "anthropic:claude-opus-5-5"
    """
    provider, sep, name = spec.partition(":")
    if not sep or not provider or not name:
        raise ValueError(f"AGENT_MODEL must look like '<provider>:<model name>', got {spec!r}")

    if provider == "ollama":
        server = settings.ollama
        check_server_url("OLLAMA_BASE_URL", server.base_url, settings.insecure_http_hosts)
        return OpenAIChatModel(
            name,
            provider=OllamaProvider(
                base_url=server.base_url,
                api_key=server.api_key or "not-set",
                http_client=_http_client(server),
            ),
        )
    if provider == "lmstudio":
        server = settings.lmstudio
        check_server_url("LMSTUDIO_BASE_URL", server.base_url, settings.insecure_http_hosts)
        return OpenAIChatModel(
            name,
            provider=OpenAIProvider(
                base_url=server.base_url,
                # LM Studio ignores the key unless auth is on, but the client requires one.
                api_key=server.api_key or "lm-studio",
                http_client=_http_client(server),
            ),
        )
    return spec


def check_server_url(name: str, url: str, insecure_hosts: frozenset[str] = frozenset()) -> None:
    """Refuse plain http:// to anything but this machine and hosts listed in INSECURE_HTTP_HOSTS.

    Over http the API key and every prompt cross the network unencrypted, and a
    machine in the middle can read or change them.
    """
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        raise ValueError(f"{name} must be an http:// or https:// URL, got {url!r}")
    host = parts.hostname
    if parts.scheme == "http" and host not in LOCAL_HOSTS and host not in insecure_hosts:
        raise ValueError(
            f"{name} uses plain http:// to a remote host ({host}). Use https:// "
            f"(see deploy/README.md), or add {host} to INSECURE_HTTP_HOSTS if this "
            "traffic never leaves a network you trust."
        )


def _http_client(server: ServerSettings) -> httpx2.AsyncClient | None:
    """None means "use Pydantic AI's default client" (the system's trusted CAs)."""
    if not server.ca_cert:
        return None
    # Trust only this CA for the model server (e.g. the gateway's own CA from deploy/).
    context = ssl.create_default_context(cafile=server.ca_cert)
    # Local models can be slow on long answers: allow 5 minutes, connect within 10 s.
    return httpx2.AsyncClient(verify=context, timeout=httpx2.Timeout(300.0, connect=10.0))
