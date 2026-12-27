import pytest

from philo.agents import load_agents


def test_all_five_personas_load():
    agents = load_agents()
    assert set(agents) == {"Deleuze", "Spinoza", "Rancière", "Foucault", "Zizek"}
    for agent in agents.values():
        assert agent.display_name
        assert len(agent.prompt) > 500  # the character briefs are long by design
        assert agent.slug


def test_yaml_can_add_a_persona(tmp_path):
    (tmp_path / "nietzsche.yaml").write_text(
        "name: Nietzsche\n"
        "display_name: 尼采\n"
        "prompt: |-\n"
        "  你是尼采。\n",
        encoding="utf-8",
    )
    agents = load_agents(tmp_path)
    assert agents["Nietzsche"].prompt == "你是尼采。"
    # built-ins are still there: YAML adds, it does not replace the registry
    assert "Zizek" in agents


def test_yaml_overrides_a_builtin(tmp_path):
    (tmp_path / "zizek.yaml").write_text(
        "name: Zizek\ndisplay_name: 齐泽克\nprompt: |-\n  短版本。\n", encoding="utf-8"
    )
    agents = load_agents(tmp_path)
    assert agents["Zizek"].prompt == "短版本。"
    assert agents["Zizek"].display_name == "齐泽克"


def test_missing_field_is_reported(tmp_path):
    (tmp_path / "broken.yaml").write_text("name: Broken\nprompt: 无显示名\n", encoding="utf-8")
    with pytest.raises(ValueError, match="display_name"):
        load_agents(tmp_path)


def test_duplicate_name_is_rejected(tmp_path):
    body = "name: Same\ndisplay_name: 同名\nprompt: |-\n  内容\n"
    (tmp_path / "a.yaml").write_text(body, encoding="utf-8")
    (tmp_path / "b.yaml").write_text(body, encoding="utf-8")
    with pytest.raises(ValueError, match="重复"):
        load_agents(tmp_path)


def test_empty_yaml_dir_falls_back_to_builtins(tmp_path):
    agents = load_agents(tmp_path)
    assert len(agents) == 5
