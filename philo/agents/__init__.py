"""Load philosopher personas from ``philo/prompts/*.yaml``.

Adding a philosopher is now a data change, not a code change: drop a YAML file
with ``name`` / ``display_name`` / ``prompt`` and it shows up in the UI and CLI.
"""

from __future__ import annotations

from pathlib import Path

import yaml

from .base import BaseAgent

PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts"
REQUIRED_FIELDS = ("name", "display_name", "prompt")

__all__ = ["BaseAgent", "load_agents", "PROMPT_DIR"]


def load_agents(directory: str | Path | None = None) -> dict[str, BaseAgent]:
    """Return ``{name: BaseAgent}`` in file-name order."""
    folder = Path(directory) if directory is not None else PROMPT_DIR
    files = sorted(folder.glob("*.yaml"))
    if not files:
        raise FileNotFoundError(f"没有找到任何哲学家配置：{folder}")

    agents: dict[str, BaseAgent] = {}
    for path in files:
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
