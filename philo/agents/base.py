"""The one piece of data every philosopher shares."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BaseAgent:
    """A role-play persona: a display name plus its system prompt."""

    name: str
    display_name: str
    prompt: str
    slug: str = ""

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("agent name must not be empty")
        if not self.prompt.strip():
            raise ValueError(f"agent {self.name!r} has an empty prompt")

    @property
    def short_name(self) -> str:
        return self.display_name or self.name
