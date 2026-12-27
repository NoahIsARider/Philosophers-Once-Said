import pytest

from philo.config import ConfigError, Settings


def test_missing_key_raises():
    with pytest.raises(ConfigError, match="API key"):
        Settings.from_env({"MODELSCOPE_API_KEY": "YOUR_MODELSCOPE_API_KEY"})


def test_legacy_variables_still_work():
    settings = Settings.from_env(
        {
            "MODELSCOPE_API_KEY": "sk-legacy",
            "MODELSCOPE_API_BASE": "https://example.com/v1/",
            "MODELSCOPE_MODEL": "legacy-model",
        }
    )
    assert settings.api_key == "sk-legacy"
    assert settings.base_url == "https://example.com/v1/"
    assert settings.model == "legacy-model"


def test_new_variables_take_precedence():
    settings = Settings.from_env(
        {
            "LLM_API_KEY": "sk-new",
            "MODELSCOPE_API_KEY": "sk-old",
            "LLM_MODEL": "new-model",
            "LLM_TEMPERATURE": "0.3",
            "MAX_HISTORY_TOKENS": "1234",
        }
    )
    assert settings.api_key == "sk-new"
    assert settings.model == "new-model"
    assert settings.temperature == pytest.approx(0.3)
    assert settings.max_history_tokens == 1234


def test_invalid_temperature_rejected():
    with pytest.raises(ConfigError, match="LLM_TEMPERATURE"):
        Settings.from_env({"LLM_API_KEY": "sk", "LLM_TEMPERATURE": "5"})


def test_non_numeric_temperature_rejected():
    with pytest.raises(ConfigError, match="必须是数字"):
        Settings.from_env({"LLM_API_KEY": "sk", "LLM_TEMPERATURE": "hot"})


def test_unknown_search_provider_rejected():
    with pytest.raises(ConfigError, match="SEARCH_PROVIDER"):
        Settings.from_env({"LLM_API_KEY": "sk", "SEARCH_PROVIDER": "google"})


def test_tavily_requires_key():
    with pytest.raises(ConfigError, match="TAVILY_API_KEY"):
        Settings.from_env({"LLM_API_KEY": "sk", "SEARCH_PROVIDER": "tavily"})


def test_valid_tavily_config():
    settings = Settings.from_env(
        {"LLM_API_KEY": "sk", "SEARCH_PROVIDER": "tavily", "TAVILY_API_KEY": "tv"}
    )
    assert settings.search_provider == "tavily"
    assert settings.tavily_api_key == "tv"
