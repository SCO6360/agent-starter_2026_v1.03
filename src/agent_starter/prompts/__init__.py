"""Prompts live as Markdown files in this folder so they are easy to edit."""

from importlib.resources import files


def load_prompt(name: str) -> str:
    """Return the text of prompts/<name>.md."""
    return files(__package__).joinpath(f"{name}.md").read_text(encoding="utf-8").strip()
