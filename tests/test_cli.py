import json

import pytest

from philo import cli
from philo.agents import BaseAgent
from philo.config import Settings
from philo.engine import DialogEngine

AGENTS = {
    "Zizek": BaseAgent(name="Zizek", display_name="齐泽克", prompt="你是齐泽克。"),
    "Foucault": BaseAgent(name="Foucault", display_name="福柯", prompt="你是福柯。"),
}


def fake_engine() -> DialogEngine:
    return DialogEngine(AGENTS, lambda model, messages, retrieved=None: iter(["答", "案"]), "test-model", 100)


@pytest.fixture
def patched(monkeypatch):
    engine = fake_engine()
    monkeypatch.setattr(cli.Settings, "from_env", classmethod(lambda cls: Settings(api_key="sk-test")))
    monkeypatch.setattr(cli, "_build_engine", lambda settings, model=None: engine)
    return engine


def test_list_agents(capsys):
    assert cli.main(["list-agents"]) == 0
    out = capsys.readouterr().out
    assert "Zizek" in out and "齐泽克" in out


def test_run_writes_jsonl(tmp_path, patched):
    out = tmp_path / "runs" / "q.jsonl"
    code = cli.main(["run", "--question", "什么是装置？", "--agents", "Zizek", "--repeats", "2", "--out", str(out)])
    assert code == 0

    rows = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 2
    assert [row["repeat"] for row in rows] == [0, 1]
    assert rows[0]["agent"] == "Zizek"
    assert rows[0]["answer"] == "答案"
    assert rows[0]["question"] == "什么是装置？"
    assert rows[0]["model"] == "test-model"


def test_run_to_stdout(tmp_path, patched, capsys):
    assert cli.main(["run", "--question", "q", "--agents", "Foucault", "--out", "-"]) == 0
    row = json.loads(capsys.readouterr().out.strip())
    assert row["agent"] == "Foucault"


def test_unknown_agent_fails_fast(patched, capsys):
    assert cli.main(["run", "--question", "q", "--agents", "Kant", "--out", "-"]) == 2
    assert "未知哲学家" in capsys.readouterr().err


def test_parser_defaults():
    args = cli.build_parser().parse_args(["run", "--question", "q"])
    assert args.agents == "all"
    assert args.repeats == 1
    assert args.out == "-"
    assert args.search is False
