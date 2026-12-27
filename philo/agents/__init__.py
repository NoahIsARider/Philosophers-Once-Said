"""Persona registry.

The five philosopher briefs are ~8k characters of carefully written prompt text.
They stay where they already live — ``agents/*.py`` — rather than being copied
into a second format that would have to be kept in sync.  This module reads them
as data (``name`` / ``display_name`` / ``get_prompt()``) and wraps them in
:class:`BaseAgent`.

You can still override or add a persona with a YAML file in ``philo/prompts/``
(``name`` / ``display_name`` / ``prompt``); a YAML entry wins over a built-in
with the same name.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import yaml

from .base import BaseAgent

PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts"
REPO_ROOT = Path(__file__).resolve().parents[2]
REQUIRED_FIELDS = ("name", "display_name", "prompt")

__all__ = ["BaseAgent", "load_agents", "PROMPT_DIR"]


def _builtin_agents() -> dict[str, BaseAgent]:
    """Wrap the classes exposed by the legacy ``agents`` package."""
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))

    try:
        package = importlib.import_module("agents")
    except ImportError:  # installed without the persona package, or renamed
        return {}

    agents: dict[str, BaseAgent] = {}
    for attr in dir(package):
        obj = getattr(package, attr)
        if not isinstance(obj, type) or not hasattr(obj, "get_prompt"):
            continue
        name = getattr(obj, "name", None)
        display = getattr(obj, "display_name", None)
        if not name or not display:
            continue
        agents[str(name)] = BaseAgent(
            name=str(name),
            display_name=str(display),
            prompt=str(obj.get_prompt()).strip(),
            slug=attr.removesuffix("Agent").lower(),
        )
    return agents


def _yaml_agents(directory: Path) -> dict[str, BaseAgent]:
    agents: dict[str, BaseAgent] = {}
    for path in sorted(directory.glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if not isinstance(data, dict):
            raise ValueError(f"{path.name} 不是合法的 YAML 映射")
        missing = [key for key in REQUIRED_FIELDS if not str(data.get(key) or "").strip()]
        if missing:
            raise ValueError(f"{path.name} 缺少字段：{', '.join(missing)}")
        agent = BaseAgent(
            name=str(data["name"]).strip(),
            display_name=str(data["display_name"]).strip(),
            prompt=str(data["prompt"]).strip(),
            slug=path.stem,
        )
        if agent.name in agents:
            raise ValueError(f"哲学家 name 重复：{agent.name!r}（{path.name}）")
        agents[agent.name] = agent
    return agents


def load_agents(directory: str | Path | None = None) -> dict[str, BaseAgent]:
    """Return ``{name: BaseAgent}``: legacy personas plus any YAML overrides."""
    folder = Path(directory) if directory is not None else PROMPT_DIR
    agents = _builtin_agents()
    for name, agent in _yaml_agents(folder).items():
        agents[name] = agent
    if not agents:
        raise FileNotFoundError(f"没有找到任何哲学家配置：{folder} 或 agents/ 包")
    return agents
