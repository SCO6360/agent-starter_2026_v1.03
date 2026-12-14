"""Settings read from environment variables (and from .env, if present)."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

DEFAULT_MODEL = "anthropic:claude-opus-5-5"
DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434/v1"
DEFAULT_LMSTUDIO_BASE_URL = "http://localhost:1234/v1"


@dataclass(frozen=True)
class Settings:
    model: str
    ollama_base_url: str
    lmstudio_base_url: str


def load_settings() -> Settings:
    """Load settings. Real environment variables take precedence over .env."""
    load_dotenv()
    return Settings(
        model=os.getenv("AGENT_MODEL") or DEFAULT_MODEL,
        ollama_base_url=os.getenv("OLLAMA_BASE_URL") or DEFAULT_OLLAMA_BASE_URL,
        lmstudio_base_url=os.getenv("LMSTUDIO_BASE_URL") or DEFAULT_LMSTUDIO_BASE_URL,
    )
