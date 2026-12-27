"""Runtime configuration loaded from environment variables.

Anything that can be configured lives here, so the rest of the code never reads
``os.environ`` directly.  Old variable names are still accepted: this project
started life pointing at ModelScope, and existing ``.env`` files keep working.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping

DEFAULT_BASE_URL = "https://api-inference.modelscope.cn/v1/"
DEFAULT_MODEL = "Qwen/Qwen2.5-7B-Instruct"
SEARCH_PROVIDERS = ("none", "playwright", "tavily")


class ConfigError(RuntimeError):
    """Raised when required configuration is missing or invalid."""


def _as_float(env: Mapping[str, str], key: str, default: float) -> float:
    raw = env.get(key)
    if raw is None or not str(raw).strip():
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise ConfigError(f"{key} 必须是数字，当前值：{raw!r}") from exc


def _as_int(env: Mapping[str, str], key: str, default: int) -> int:
    raw = env.get(key)
    if raw is None or not str(raw).strip():
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigError(f"{key} 必须是整数，当前值：{raw!r}") from exc


@dataclass(frozen=True)
class Settings:
    api_key: str
    base_url: str = DEFAULT_BASE_URL
    model: str = DEFAULT_MODEL
    temperature: float = 0.8
    max_history_tokens: int = 6000
    search_provider: str = "none"
    tavily_api_key: str | None = None

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Settings":
        if env is None:
            try:
                from dotenv import load_dotenv

                load_dotenv()
            except ImportError:  # dotenv is optional; plain env vars still work
                pass
            env = os.environ
        env = dict(env)

        api_key = (env.get("LLM_API_KEY") or env.get("MODELSCOPE_API_KEY") or "").strip()
        if not api_key or api_key.startswith("YOUR_"):
            raise ConfigError(
                "缺少 API key：把 .env.example 复制成 .env，并填写 LLM_API_KEY。"
                "（旧变量名 MODELSCOPE_API_KEY 仍然兼容）"
            )

        temperature = _as_float(env, "LLM_TEMPERATURE", 0.8)
        if not 0.0 <= temperature <= 2.0:
            raise ConfigError(f"LLM_TEMPERATURE 应在 0~2 之间，当前值：{temperature}")

        max_history_tokens = _as_int(env, "MAX_HISTORY_TOKENS", 6000)
        if max_history_tokens < 0:
            raise ConfigError("MAX_HISTORY_TOKENS 不能为负数")

        provider = (env.get("SEARCH_PROVIDER") or "none").strip().lower()
        if provider not in SEARCH_PROVIDERS:
            raise ConfigError(f"SEARCH_PROVIDER 只能是 {SEARCH_PROVIDERS}，当前值：{provider!r}")

        tavily_api_key = (env.get("TAVILY_API_KEY") or "").strip() or None
        if provider == "tavily" and not tavily_api_key:
            raise ConfigError("SEARCH_PROVIDER=tavily 时必须同时设置 TAVILY_API_KEY")

        return cls(
            api_key=api_key,
            base_url=(env.get("LLM_BASE_URL") or env.get("MODELSCOPE_API_BASE") or DEFAULT_BASE_URL).strip(),
            model=(env.get("LLM_MODEL") or env.get("MODELSCOPE_MODEL") or DEFAULT_MODEL).strip(),
            temperature=temperature,
            max_history_tokens=max_history_tokens,
            search_provider=provider,
            tavily_api_key=tavily_api_key,
        )
