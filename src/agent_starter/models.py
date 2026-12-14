"""Turn an AGENT_MODEL string like "ollama:llama3.2" into a Pydantic AI model."""

from pydantic_ai.models import Model
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.ollama import OllamaProvider
from pydantic_ai.providers.openai import OpenAIProvider

from agent_starter.config import Settings


def resolve_model(spec: str, settings: Settings) -> Model | str:
    """Return something Pydantic AI's Agent accepts as a model.

    - "lmstudio:<name>"  -> LM Studio's OpenAI-compatible server (our own prefix)
    - "ollama:<name>"    -> Ollama, using the base URL from settings
    - anything else      -> passed through to Pydantic AI unchanged,
                            e.g. "anthropic:claude-opus-5-5"
    """
    provider, sep, name = spec.partition(":")
    if not sep or not provider or not name:
        raise ValueError(f"AGENT_MODEL must look like '<provider>:<model name>', got {spec!r}")

    if provider == "lmstudio":
        # LM Studio ignores the API key, but the OpenAI client requires one.
        return OpenAIChatModel(
            name,
            provider=OpenAIProvider(base_url=settings.lmstudio_base_url, api_key="lm-studio"),
        )
    if provider == "ollama":
        return OpenAIChatModel(name, provider=OllamaProvider(base_url=settings.ollama_base_url))
    return spec
