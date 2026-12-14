import pytest
from pydantic_ai.models.openai import OpenAIChatModel

from agent_starter.config import ServerSettings, Settings
from agent_starter.models import check_server_url, resolve_model


def make_settings(ollama_url="https://ollama.test/v1", lmstudio_url="https://lmstudio.test/v1"):
    return Settings(
        model="unused",
        ollama=ServerSettings(base_url=ollama_url, api_key="secret-key"),
        lmstudio=ServerSettings(base_url=lmstudio_url),
    )


def test_anthropic_passes_through():
    spec = "anthropic:claude-opus-5-5"
    assert resolve_model(spec, make_settings()) == spec


@pytest.mark.parametrize(
    ("spec", "base_url"),
    [
        ("lmstudio:qwen3-8b", "https://lmstudio.test/v1/"),
        ("ollama:qwen3.5:4b", "https://ollama.test/v1/"),
    ],
)
def test_local_providers_use_configured_url(spec, base_url):
    model = resolve_model(spec, make_settings())
    assert isinstance(model, OpenAIChatModel)
    assert model.model_name == spec.split(":", 1)[1]
    assert str(model.client.base_url) == base_url


def test_ollama_sends_api_key():
    model = resolve_model("ollama:qwen3.5:4b", make_settings())
    assert model.client.api_key == "secret-key"


@pytest.mark.parametrize("spec", ["claude-opus-5-5", "lmstudio:", ":model"])
def test_bad_spec_raises(spec):
    with pytest.raises(ValueError):
        resolve_model(spec, make_settings())


@pytest.mark.parametrize(
    "url",
    [
        "https://10.0.0.5:8443/v1",
        "http://localhost:11434/v1",
        "http://127.0.0.1:1234/v1",
        "http://[::1]:11434/v1",
    ],
)
def test_allowed_urls(url):
    check_server_url("X", url)


@pytest.mark.parametrize("url", ["http://10.0.0.5:11434/v1", "ftp://x/v1", "not a url"])
def test_rejected_urls(url):
    with pytest.raises(ValueError):
        check_server_url("X", url)


def test_insecure_http_allowed_only_for_listed_hosts():
    listed = frozenset({"192.0.2.21"})
    check_server_url("X", "http://192.0.2.21:11434/v1", listed)
    with pytest.raises(ValueError):
        check_server_url("X", "http://192.0.2.99:11434/v1", listed)


@pytest.mark.parametrize(
    ("value", "expected"),
    [("", set()), ("192.0.2.21", {"192.0.2.21"}), (" Ollama.LAN , [::1] ,", {"ollama.lan", "::1"})],
)
def test_insecure_http_hosts_setting(monkeypatch, tmp_path, value, expected):
    from agent_starter.config import load_settings

    monkeypatch.chdir(tmp_path)  # no .env here
    monkeypatch.setenv("INSECURE_HTTP_HOSTS", value)
    assert load_settings().insecure_http_hosts == expected


def test_remote_http_refused_when_resolving():
    with pytest.raises(ValueError, match="https"):
        resolve_model("ollama:x", make_settings(ollama_url="http://10.0.0.5:11434/v1"))
