"""LLM provider adapters: anything OpenAI-compatible works (ModelScope, Kimi,
DeepSeek, a local vLLM, ...).  Keeping this behind one function means the core
never imports ``openai`` and tests never need a network.
"""

from __future__ import annotations

from typing import Iterable, Iterator, Sequence

from .config import Settings
from .engine import CompletionFn
from .search import SearchHit


def openai_completion(settings: Settings) -> CompletionFn:
    """Build a streaming completion function bound to ``settings``."""
    from openai import OpenAI  # imported lazily so tests/CLI help work without it

    client = OpenAI(base_url=settings.base_url, api_key=settings.api_key)

    def complete(
        model: str,
        messages: list[dict],
        retrieved: Sequence[SearchHit] | None = None,
    ) -> Iterator[str]:
        stream = client.chat.completions.create(
            model=model,
            messages=messages,
            stream=True,
            temperature=settings.temperature,
        )
        for chunk in stream:
            choices = getattr(chunk, "choices", None) or []
            if not choices:
                continue
            delta = getattr(choices[0], "delta", None)
            content = getattr(delta, "content", None) if delta is not None else None
            if content:
                yield content

    return complete


def static_completion(chunks: Iterable[str]) -> CompletionFn:
    """A canned completion used by tests and demos."""

    def complete(model: str, messages: list[dict], retrieved: Sequence[SearchHit] | None = None) -> Iterator[str]:
        for chunk in chunks:
            yield chunk

    return complete
