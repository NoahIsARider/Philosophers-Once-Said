# Philosopher Once Said

Talk to five philosophers at once. Each persona (Deleuze, Spinoza, Rancière, Foucault, Žižek) is a system prompt; the app runs them side by side on any OpenAI-compatible endpoint, so you can compare how different theoretical traditions answer the same question.

Two front ends share one core:

- **desktop app** (`python app.py`) — pick philosophers, chat, optionally attach web search results;
- **headless CLI** (`python -m philo run ...`) — batch several questions × several personas and dump JSONL, for reading, diffing or scoring later.

> `v0.2` is a rewrite of the original single-file prototype: the conversation core no longer touches Tk, history is trimmed to a budget, search results are injected per request instead of being faked into the dialogue history, and everything below is covered by tests.

## Install

```bash
git clone https://github.com/NoahIsARider/Philosophers-Once-Said.git
cd Philosophers-Once-Said
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # then fill in LLM_API_KEY
```

Optional: `python -m playwright install chromium` if you want the Playwright search backend.

## Run

```bash
python app.py               # desktop app
python -m philo list-agents # list personas
```

In the app: tick one or more philosophers, type, send (`Ctrl+Enter`). 「停止」cancels generation mid-stream; the partial answer is kept in history on purpose.

## Batch mode (the research part)

```bash
# same question to three personas, three samples each, one JSONL row per sample
python -m philo run \
  --question "算法推荐是解放还是规训？" \
  --agents Zizek,Foucault,Deleuze \
  --repeats 3 \
  --out runs/recommendation.jsonl
```

Each row:

```json
{"ts": "2026-12-27T08:00:00+00:00", "repeat": 0, "agent": "Zizek",
 "display_name": "齐泽克", "question": "...", "answer": "...",
 "model": "Qwen/Qwen2.5-7B-Instruct", "retrieved": []}
```

History is reset between samples, so repeats are independent — which is what you want if you are measuring stance consistency or style fidelity later.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `LLM_API_KEY` | — (required) | key for any OpenAI-compatible endpoint |
| `LLM_BASE_URL` | `https://api-inference.modelscope.cn/v1/` | endpoint |
| `LLM_MODEL` | `Qwen/Qwen2.5-7B-Instruct` | model id |
| `LLM_TEMPERATURE` | `0.8` | 0–2 |
| `MAX_HISTORY_TOKENS` | `6000` | history budget; oldest turns are dropped first |
| `SEARCH_PROVIDER` | `none` | `none` / `playwright` (Baidu scrape) / `tavily` (API) |
| `TAVILY_API_KEY` | — | required when provider is `tavily` |

Legacy names (`MODELSCOPE_API_KEY`, `MODELSCOPE_API_BASE`, `MODELSCOPE_MODEL`) still work.

## Layout

```
agents/            the five built-in personas (name / display_name / get_prompt)
philo/
  config.py        environment → Settings, validated
  agents/          BaseAgent + registry (built-ins + optional YAML overrides)
  prompts/         optional: YAML to add or override a persona
  engine.py        history, trimming, message building, streaming
  search.py        SearchHit + Baidu parser + Playwright/Tavily backends
  providers.py     OpenAI-compatible streaming wrapper
  cli.py           list-agents / run
  ui/app.py        Tk shell: queue + after(), never Tk from a worker thread
app.py             desktop entry point
tests/             pytest, fully offline
```

## Add a philosopher

Drop a YAML file in `philo/prompts/` — no code change, picked up on next start:

```yaml
name: Nietzsche
display_name: 尼采
prompt: |-
  你是尼采……
```

A YAML entry with an existing name overrides that built-in; new names are added.
(The five built-ins stay as `agents/*.py` — moving 8k characters of prompt text
into a second format would only create two copies to keep in sync.)

## Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

38 tests, no network, no API key, no GPU: config validation, persona loading/override, message assembly, budget trimming, retrieval non-persistence, HTML parsing, CLI output.

## Limitations

- Personas are prompts, not fine-tuned models; they will drift on long conversations.
- The Playwright backend scrapes Baidu and will break when the SERP markup changes; `tavily` is the stable option.
- No tokenizer is loaded, so `MAX_HISTORY_TOKENS` is an estimate (CJK ≈ 1 token/char, Latin ≈ 1/4).

MIT licensed.
