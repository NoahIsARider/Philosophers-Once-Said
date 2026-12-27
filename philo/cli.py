"""Headless entry point — the piece that makes this usable as an experiment rig.

    python -m philo list-agents
    python -m philo run --question "什么是装置？" --agents Zizek,Foucault --repeats 3 --out runs/q.jsonl

Every sample is written as one JSONL row, so a batch run can be scored later
without touching the desktop app.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

from .agents import load_agents
from .config import ConfigError, Settings
from .engine import DialogEngine
from .providers import openai_completion
from .search import SearchHit, build_searcher


def _build_engine(settings: Settings, model: str | None = None) -> DialogEngine:
    return DialogEngine(
        agents=load_agents(),
        completion=openai_completion(settings),
        model=model or settings.model,
        max_history_tokens=settings.max_history_tokens,
    )


def _list_agents() -> int:
    agents = load_agents()
    width = max(len(agent.name) for agent in agents.values())
    for agent in agents.values():
        print(f"{agent.name.ljust(width)}  {agent.display_name}  ({agent.slug}.yaml)")
    return 0


def _run(args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    engine = _build_engine(settings, args.model)

    names = engine.agent_names if args.agents in (None, "", "all") else [
        part.strip() for part in args.agents.split(",") if part.strip()
    ]
    for name in names:
        engine.agent(name)  # fail fast on typos before spending tokens

    retrieved: Sequence[SearchHit] = []
    if args.search:
        searcher = build_searcher(settings)
        if searcher is None:
            raise ConfigError("--search 需要先设置 SEARCH_PROVIDER=playwright 或 tavily")
        retrieved = searcher.search(args.question, limit=args.search_results)

    rows = []
    for repeat in range(args.repeats):
        for name in names:
            engine.reset()  # independent samples: no cross-contamination
            answer = engine.chat(name, args.question, retrieved=retrieved)
            rows.append(
                {
                    "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "repeat": repeat,
                    "agent": name,
                    "display_name": engine.agent(name).display_name,
                    "question": args.question,
                    "answer": answer,
                    "model": engine.model,
                    "retrieved": [hit.title for hit in retrieved],
                }
            )

    if args.out == "-":
        for row in rows:
            print(json.dumps(row, ensure_ascii=False))
    else:
        path = Path(args.out)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"已写入 {len(rows)} 条结果 → {path}", file=sys.stderr)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="philo", description="哲学家对话系统（命令行）")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list-agents", help="列出可用哲学家")

    run = sub.add_parser("run", help="批量向一位或多位哲学家提问")
    run.add_argument("--question", required=True, help="要问的问题")
    run.add_argument("--agents", default="all", help="逗号分隔的哲学家 name，默认全部")
    run.add_argument("--repeats", type=int, default=1, help="每个哲学家重复采样次数")
    run.add_argument("--out", default="-", help="JSONL 输出路径，'-' 表示打印到 stdout")
    run.add_argument("--model", default=None, help="覆盖 LLM_MODEL")
    run.add_argument("--search", action="store_true", help="提问前先检索一次")
    run.add_argument("--search-results", type=int, default=5, help="检索条数")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "list-agents":
            return _list_agents()
        return _run(args)
    except (ConfigError, ValueError, FileNotFoundError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
