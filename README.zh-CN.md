# Philosopher Once Said

同时和五位哲学家对话。每个角色（德勒兹、斯宾诺莎、朗西埃、福柯、齐泽克）就是一段 system prompt，在同一问题上并排跑，方便比较不同理论传统给出的答案。

两个前端共用一套核心：

- **桌面应用**（`python app.py`）：勾选哲学家、聊天，可选地附加检索资料；
- **命令行**（`python -m philo run ...`）：多问题 × 多角色批量采样，输出 JSONL，便于事后阅读、对比或评分。

> `v0.2` 是对原单文件原型的重写：对话核心不再直接操作 Tk；历史按预算截断；检索结果按次注入，而不是伪造进对话历史；下面的行为都有测试覆盖。

## 安装

```bash
git clone https://github.com/NoahIsARider/Philosophers-Once-Said.git
cd Philosophers-Once-Said
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # 填入 LLM_API_KEY
```

想用 Playwright 检索，再执行 `python -m playwright install chromium`。

## 运行

```bash
python app.py               # 桌面应用
python -m philo list-agents # 列出可用角色
```

界面里勾选哲学家、输入、发送（`Ctrl+Enter`）。「停止」可以在流式生成中途取消，已生成的部分会保留进历史。

## 批量模式（做实验用）

```bash
python -m philo run \
  --question "算法推荐是解放还是规训？" \
  --agents Zizek,Foucault,Deleuze \
  --repeats 3 \
  --out runs/recommendation.jsonl
```

每行一条样本：

```json
{"ts": "2026-12-27T08:00:00+00:00", "repeat": 0, "agent": "Zizek",
 "display_name": "齐泽克", "question": "...", "answer": "...",
 "model": "Qwen/Qwen2.5-7B-Instruct", "retrieved": []}
```

每次采样前会清空历史，保证重复采样相互独立——这正是做立场一致性、风格保真度测量时需要的。

## 配置

| 变量 | 默认值 | 说明 |
|---|---|---|
| `LLM_API_KEY` | 必填 | 任意 OpenAI 兼容端点的 key |
| `LLM_BASE_URL` | `https://api-inference.modelscope.cn/v1/` | 端点 |
| `LLM_MODEL` | `Qwen/Qwen2.5-7B-Instruct` | 模型 id |
| `LLM_TEMPERATURE` | `0.8` | 0–2 |
| `MAX_HISTORY_TOKENS` | `6000` | 历史预算，超出从最旧一轮开始丢 |
| `SEARCH_PROVIDER` | `none` | `none` / `playwright`（百度抓取）/ `tavily`（API） |
| `TAVILY_API_KEY` | — | provider 为 `tavily` 时必填 |

旧变量名（`MODELSCOPE_API_KEY`、`MODELSCOPE_API_BASE`、`MODELSCOPE_MODEL`）仍然兼容。

## 目录结构

```
agents/            内置的五位哲学家（name / display_name / get_prompt）
philo/
  config.py        环境变量 → Settings，带校验
  agents/          BaseAgent 与角色注册表（内置 + 可选 YAML 覆盖）
  prompts/         可选：用 YAML 新增或覆盖角色
  engine.py        历史、截断、消息组装、流式生成
  search.py        SearchHit + 百度解析 + Playwright/Tavily 后端
  providers.py     OpenAI 兼容的流式封装
  cli.py           list-agents / run
  ui/app.py        Tk 外壳：queue + after()，工作线程绝不碰 Tk
app.py             桌面入口
tests/             pytest，完全离线
```

## 加一位哲学家

在 `philo/prompts/` 里放一个 YAML，不用改代码，下次启动即生效：

```yaml
name: Nietzsche
display_name: 尼采
prompt: |-
  你是尼采……
```

同名 YAML 会覆盖内置角色，新名字则追加。内置的五份 prompt 仍留在 `agents/*.py`——把 8000 字 prompt 再抄一份到 YAML，只会造成两份需要同步的副本。

## 测试

```bash
pip install -r requirements-dev.txt
pytest -q
```

38 个测试，不需网络、不需要 key、不需要 GPU：配置校验、角色加载与覆盖、消息组装、预算截断、检索不入历史、HTML 解析、命令行输出。

## 已知限制

- 角色是 prompt 而非微调模型，长对话里会逐渐跑偏。
- Playwright 后端靠抓百度，页面结构一变就会失效；要稳定请用 `tavily`。
- 没有加载 tokenizer，`MAX_HISTORY_TOKENS` 是估算（中文约 1 token/字，英文约 1/4）。

MIT 协议。
