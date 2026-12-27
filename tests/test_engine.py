import pytest

from philo.agents import BaseAgent
from philo.engine import DialogEngine, Turn, estimate_tokens
from philo.search import SearchHit

AGENTS = {
    "Zizek": BaseAgent(name="Zizek", display_name="齐泽克", prompt="你是齐泽克。"),
    "Foucault": BaseAgent(name="Foucault", display_name="福柯", prompt="你是福柯。"),
}


class Recorder:
    """A completion fn that records the messages it was called with."""

    def __init__(self, chunks=("意", "识", "形态")):
        self.chunks = chunks
        self.calls = []

    def __call__(self, model, messages, retrieved=None):
        self.calls.append({"model": model, "messages": messages, "retrieved": retrieved})
        yield from self.chunks


def make_engine(**kwargs):
    completion = Recorder()
    engine = DialogEngine(AGENTS, completion, model="test-model", **kwargs)
    return engine, completion


def test_messages_shape():
    engine, recorder = make_engine()
    engine.chat("Zizek", "什么是装置？")
    messages = recorder.calls[0]["messages"]
    assert messages[0] == {"role": "system", "content": "你是齐泽克。"}
    assert messages[-1] == {"role": "user", "content": "什么是装置？"}
    assert recorder.calls[0]["model"] == "test-model"


def test_history_is_replayed_in_order():
    engine, recorder = make_engine()
    engine.chat("Zizek", "第一问")
    engine.chat("Zizek", "第二问")
    messages = recorder.calls[1]["messages"]
    roles = [message["role"] for message in messages]
    assert roles == ["system", "user", "assistant", "user"]
    assert messages[1]["content"] == "第一问"
    assert messages[2]["content"] == "意识形态"


def test_retrieval_is_injected_but_never_persisted():
    engine, recorder = make_engine()
    hits = [SearchHit(title="装置", url="https://example.org", snippet="装配体")]

    engine.chat("Zizek", "第一问", retrieved=hits)
    first = recorder.calls[0]["messages"]
    assert [message["role"] for message in first] == ["system", "system", "user"]
    assert "https://example.org" in first[1]["content"]

    engine.chat("Zizek", "第二问")
    second = recorder.calls[1]["messages"]
    assert sum(1 for message in second if message["role"] == "system") == 1
    assert all("https://example.org" not in message["content"] for message in second)
    assert len(engine.history("Zizek")) == 2


def test_empty_retrieval_adds_no_system_message():
    engine, recorder = make_engine()
    engine.chat("Zizek", "问题", retrieved=[])
    assert sum(1 for m in recorder.calls[0]["messages"] if m["role"] == "system") == 1


def test_stream_does_not_touch_history_until_commit():
    engine, _ = make_engine()
    chunks = list(engine.stream("Zizek", "问题"))
    assert chunks == ["意", "识", "形态"]
    assert engine.history("Zizek") == []

    engine.commit("Zizek", "问题", "意识形态")
    assert engine.history("Zizek") == [Turn(user="问题", assistant="意识形态")]


def test_history_is_trimmed_to_budget():
    engine, recorder = make_engine(max_history_tokens=40)
    for index in range(5):
        engine.commit("Zizek", f"第{index}问" + "。" * 5, f"第{index}答" + "。" * 5)

    engine.chat("Zizek", "最新问题")
    messages = recorder.calls[-1]["messages"]
    users = [m["content"] for m in messages if m["role"] == "user"]
    assert users[-1] == "最新问题"
    assert "第0问。。。。。" not in users          # oldest dropped
    assert len(users) < 6                          # some trimming happened
    assert "第4问。。。。。" in users              # newest kept


def test_zero_budget_keeps_only_current_question():
    engine, recorder = make_engine(max_history_tokens=0)
    engine.commit("Zizek", "旧问题", "旧回答")
    engine.chat("Zizek", "新问题")
    messages = recorder.calls[-1]["messages"]
    assert [m["content"] for m in messages if m["role"] == "user"] == ["新问题"]


def test_reset_clears_one_or_all():
    engine, _ = make_engine()
    engine.chat("Zizek", "a")
    engine.chat("Foucault", "b")
    engine.reset("Zizek")
    assert engine.history("Zizek") == []
    assert len(engine.history("Foucault")) == 1
    engine.reset()
    assert engine.history("Foucault") == []


def test_unknown_agent_and_empty_text_are_rejected():
    engine, _ = make_engine()
    with pytest.raises(ValueError, match="未知哲学家"):
        engine.agent("Kant")
    with pytest.raises(ValueError, match="不能为空"):
        engine.build_messages("Zizek", "   ")


def test_token_estimate_is_monotonic():
    assert estimate_tokens("") == 0
    assert estimate_tokens("意识形态") == 4
    assert estimate_tokens("hello world") > 0
    assert estimate_tokens("一" * 100) > estimate_tokens("一" * 10)


def test_alias_lookup_is_case_insensitive():
    engine, _ = make_engine()
    assert engine.canonical_name("zizek") == "Zizek"
    assert engine.display_name("ZIZEK") == "齐泽克"
    engine.chat("zizek", "问题")
    assert len(engine.history("Zizek")) == 1
