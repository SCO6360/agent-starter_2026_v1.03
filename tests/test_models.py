import pytest
from pydantic_ai.models.openai import OpenAIChatModel

from agent_starter.config import Settings
from agent_starter.models import resolve_model

SETTINGS = Settings(
    model="unused",
    ollama_base_url="http://ollama.test/v1",
    lmstudio_base_url="http://lmstudio.test/v1",
)


def test_anthropic_passes_through():
    assert resolve_model("anthropic:claude-opus-5-5", SETTINGS) == "anthropic:claude-opus-5-5"


@pytest.mark.parametrize(
    ("spec", "base_url"),
    [
        ("lmstudio:qwen3-8b", "http://lmstudio.test/v1/"),
        ("ollama:llama3.2", "http://ollama.test/v1/"),
    ],
)
def test_local_providers_use_configured_url(spec, base_url):
    model = resolve_model(spec, SETTINGS)
    assert isinstance(model, OpenAIChatModel)
    assert model.model_name == spec.split(":", 1)[1]
    assert str(model.client.base_url) == base_url


@pytest.mark.parametrize("spec", ["claude-opus-5-5", "lmstudio:", ":model"])
def test_bad_spec_raises(spec):
    with pytest.raises(ValueError):
        resolve_model(spec, SETTINGS)
