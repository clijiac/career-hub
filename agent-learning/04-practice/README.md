# 04-practice · 练习项目

> **核心规则（原帖）**：这些练习要**全程手写，禁止 AI 生成**。`starter/` 是给你填的骨架；
> `solution/` 是参考答案——先自己写完再看（每个文件第一行也写了这句话）。
> 测试完全离线（无需 API key、不联网），同一套测试既能测你的 starter 也能测 solution。

## 练习总览

| 练习 | 对应讲义 | 验收标准 |
| --- | --- | --- |
| [01-nano-agent](01-nano-agent/) | [04](../02-notes/04-nano-agent.md) | function-calling while 循环、多 tool_calls 配对、错误回传、max_steps、路径沙箱 |
| [02-mcp-server](02-mcp-server/) | [06](../02-notes/06-mcp.md) | 纯标准库 stdio server：握手、tools/resources、isError/-3260x；附 SDK 对照版 |
| [03-langchain-agent](03-langchain-agent/) | [09](../02-notes/09-langchain.md) | create_agent、@tool/args_schema、SummarizationMiddleware、before_model、checkpointer、callback |
| [04-langgraph-intent-router](04-langgraph-intent-router/) | [10](../02-notes/10-langgraph.md) | 意图路由图、interrupt 澄清、clarify_count 上限、转人工 |
| [05-rag-finance-qa](05-rag-finance-qa/) | [14-16](../02-notes/14-rag-basics.md) | 切分、手写 BM25、hybrid+RRF、引用拒答、golden set 指标对比 |
| [06-multi-agent](06-multi-agent/) | [18](../02-notes/18-multi-agent.md) | 手写 supervisor、Command(goto)、共享 state、max_rounds |
| [07-agent-eval](07-agent-eval/) | [19](../02-notes/19-evaluation.md) | tasks.jsonl、N trials、三类 grader、pass@k、Markdown 报告 |
| [08-fastapi-agent-service](08-fastapi-agent-service/) | [22](../02-notes/22-fastapi.md) | /chat、/chat/stream SSE、Depends、中间件、lifespan、异常处理 |

## 环境搭建（给使用者的正常流程）

```bash
# 在 04-practice 目录下
python -m venv .venv
# Git Bash:  source .venv/Scripts/activate
# PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env        # 填你的 OpenAI-compatible key/base_url/model（跑 main.py 才需要）
```

## 怎么跑测试

```bash
pytest                       # 测你的 starter（默认）
PRACTICE_IMPL=solution pytest        # 测参考答案（Git Bash）
$env:PRACTICE_IMPL='solution'; pytest   # PowerShell
pytest 01-nano-agent         # 只跑某个练习
```

预期：`PRACTICE_IMPL=starter` 时未完成的练习以 `NotImplementedError` 失败；
完成某练习后该练习的测试应全过。

## LLM 配置

`.env`（见 `.env.example`）：任何 OpenAI-compatible 端点皆可——
DeepSeek / Qwen / Moonshot / Ollama：`OPENAI_API_KEY` / `OPENAI_BASE_URL` / `MODEL`。
测试不需要真实 key（用 `common/fakes.py`）；`main.py` 才需要。

## 目录约定

```
NN-name/
  README.md    # 目标 + 讲义链接 + 验收 checklist + 提示 + 进阶
  starter/     # 骨架：真实签名 + docstring + # TODO(n)；未实现处 raise NotImplementedError
  solution/    # 参考实现 + main.py（第一行注释：先自己写完再看）
  tests/       # pytest，全离线
```
