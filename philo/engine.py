"""Dialogue orchestration, free of any UI toolkit.

``app.py`` used to own the GUI, the HTTP call, the history and the search
callback at once, which made the behaviour impossible to test and impossible to
reuse in batch experiments.  This module is the whole conversation logic:

* history is stored as ``Turn`` pairs and trimmed to a token budget;
* retrieved documents are injected per request and never persisted;
* streaming and history updates are two explicit steps (``stream`` / ``commit``)
  so a caller can cancel mid-generation without corrupting the history.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable, Iterator, Sequence

from .agents import BaseAgent, load_agents
from .search import SearchHit, build_context_block


def estimate_tokens(text: str) -> int:
    """Cheap, dependency-free token estimate (CJK ≈ 1 token/char, latin ≈ 1/4)."""
    if not text:
        return 0
    cjk = sum(1 for char in text if "\u4e00" <= char <= "\u9fff")
    latin = len(text) - cjk
    return cjk + (latin + 3) // 4


@dataclass(frozen=True)
class Turn:
    user: str
    assistant: str


CompletionFn = Callable[[str, list[dict], Sequence[SearchHit] | None], Iterable[str]]


class DialogEngine:
    def __init__(
        self,
        agents: dict[str, BaseAgent],
        completion: CompletionFn,
        model: str,
        max_history_tokens: int = 6000,
    ) -> None:
        if not agents:
            raise ValueError("至少需要一个 agent")
        if max_history_tokens < 0:
            raise ValueError("max_history_tokens 不能为负数")
        self._agents = dict(agents)
        self._completion = completion
        self._model = model
        self._max_history_tokens = max_history_tokens
        self._history: dict[str, list[Turn]] = {name: [] for name in self._agents}

        # Accept "Zizek", "zizek" or the file stem ("zizek") from the CLI.
        self._lookup: dict[str, str] = {}
        for key, agent in self._agents.items():
            for alias in (key, agent.name, agent.slug):
                if alias:
                    self._lookup.setdefault(alias.lower(), key)

    # -- introspection -----------------------------------------------------
    @property
    def agents(self) -> dict[str, BaseAgent]:
        return dict(self._agents)

    @property
    def agent_names(self) -> list[str]:
        return list(self._agents)

    @property
    def model(self) -> str:
        return self._model

    @property
    def max_history_tokens(self) -> int:
        return self._max_history_tokens

    def agent(self, name: str) -> BaseAgent:
        key = self._lookup.get(str(name).strip().lower())
        if key is None:
            raise ValueError(f"未知哲学家 {name!r}，可选：{', '.join(self._agents)}")
        return self._agents[key]

    def canonical_name(self, name: str) -> str:
        self.agent(name)  # validate through the same path
        return self._lookup[str(name).strip().lower()]

    def display_name(self, name: str) -> str:
        return self.agent(name).display_name

    def history(self, name: str) -> list[Turn]:
        return list(self._history[self.canonical_name(name)])

    # -- message building --------------------------------------------------
    def _trimmed_history(self, name: str) -> list[Turn]:
        kept: list[Turn] = []
        used = 0
        for turn in reversed(self._history[self.canonical_name(name)]):
            cost = estimate_tokens(turn.user) + estimate_tokens(turn.assistant) + 8
            if used + cost > self._max_history_tokens:
                break
            kept.append(turn)
            used += cost
        return list(reversed(kept))

    def build_messages(
        self,
        name: str,
        user_text: str,
        retrieved: Sequence[SearchHit] | None = None,
    ) -> list[dict]:
        if not user_text.strip():
            raise ValueError("user_text 不能为空")

        messages: list[dict] = [{"role": "system", "content": self.agent(name).prompt}]
        context = build_context_block(retrieved or [])
        if context:
            messages.append({"role": "system", "content": context})
        for turn in self._trimmed_history(name):
            messages.append({"role": "user", "content": turn.user})
            messages.append({"role": "assistant", "content": turn.assistant})
        messages.append({"role": "user", "content": user_text})
        return messages

    # -- generation --------------------------------------------------------
    def stream(
        self,
        name: str,
        user_text: str,
        retrieved: Sequence[SearchHit] | None = None,
    ) -> Iterator[str]:
        """Yield response chunks.  History is untouched until :meth:`commit`."""
        messages = self.build_messages(name, user_text, retrieved)
        for chunk in self._completion(self._model, messages, retrieved):
            if chunk:
                yield chunk

    def commit(self, name: str, user_text: str, assistant_text: str) -> Turn:
        key = self.canonical_name(name)
        turn = Turn(user=user_text, assistant=assistant_text)
        self._history[key].append(turn)
        return turn

    def chat(
        self,
        name: str,
        user_text: str,
        retrieved: Sequence[SearchHit] | None = None,
    ) -> str:
        """Stream to completion and remember the exchange."""
        answer = "".join(self.stream(name, user_text, retrieved))
        self.commit(name, user_text, answer)
        return answer

    def reset(self, name: str | None = None) -> None:
        if name is None:
            for key in self._history:
                self._history[key].clear()
            return
        self._history[self.canonical_name(name)].clear()


def load_default_agents() -> dict[str, BaseAgent]:
    return load_agents()
