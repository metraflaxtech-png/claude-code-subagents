"""The subagent definitions bundled with this package."""

from __future__ import annotations

from importlib import resources

import yaml


def agent_names() -> list[str]:
    root = resources.files(__package__).joinpath("agents")
    return sorted(p.name[:-3] for p in root.iterdir() if p.name.endswith(".md"))


def agent_text(name: str) -> str:
    return resources.files(__package__).joinpath("agents", f"{name}.md").read_text(encoding="utf-8")


def agent_meta(name: str) -> dict:
    text = agent_text(name)
    return yaml.safe_load(text.split("---", 2)[1])
