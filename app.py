"""Desktop entry point: ``python app.py``."""

from __future__ import annotations

from philo.agents import load_agents
from philo.config import ConfigError, Settings
from philo.engine import DialogEngine
from philo.providers import openai_completion
from philo.search import build_searcher


def build() -> tuple[DialogEngine, object | None]:
    settings = Settings.from_env()
    engine = DialogEngine(
        agents=load_agents(),
        completion=openai_completion(settings),
        model=settings.model,
        max_history_tokens=settings.max_history_tokens,
    )
    return engine, build_searcher(settings)


def main() -> int:
    try:
        engine, searcher = build()
    except ConfigError as exc:
        print(f"配置错误：{exc}")
        return 2

    from philo.ui.app import main as run_ui

    run_ui(engine, searcher)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
