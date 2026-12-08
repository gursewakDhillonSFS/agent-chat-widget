# agent-chat-widget

Installable Python SDK that turns company docs into a floating chat widget for any landing page.

- **RAG over your docs** — ingest PDFs, URLs, YouTube transcripts, or raw text into a local Chroma knowledge base
- **FastAPI SSE server** — streaming `/chat/stream`, `/ingest`, `/config`, and `/widget.js`
- **Shadow DOM widget** — zero-dependency `widget.js` that embeds on any HTML site without CSS conflicts

Optional extras (billing MCP actions, Human-in-the-Loop approvals, Tavily web search) ship with the package but are disabled in the dummy landing example.

## Install from GitHub

Requires **Python 3.11+** (3.12 recommended).

```bash
# with pip (use a 3.11+ venv)
pip install "git+https://github.com/gursewakDhillonSFS/agent-chat-widget.git"

# or with uv
uv pip install "git+https://github.com/gursewakDhillonSFS/agent-chat-widget.git"
```

## Configure

```bash
cp .env.example .env
# set GROQ_API_KEY=...
```

| Variable | Required | Purpose |
|----------|----------|---------|
| `GROQ_API_KEY` | Yes (default model) | LLM via Groq (`groq:openai/gpt-oss-20b`) |
| `TAVILY_API_KEY` | No | Live web search when `enable_web_search=True` |
| `LANGSMITH_API_KEY` | No | Tracing / observability |

## Minimal usage — docs FAQ on a landing page

```python
from agent_chat_widget import AgentChatBot, BotConfig, ThemeConfig

bot = AgentChatBot(
    config=BotConfig(
        title="Acme Support",
        theme=ThemeConfig(primary_color="#2563eb"),
        enable_mcp_billing=False,
        enable_web_search=False,
    )
)

# Point at your company docs
bot.ingest_urls(["https://docs.example.com/faq"])
# bot.ingest_pdfs(["./policy.pdf"])
# bot.ingest_text("Refunds within 30 days.", source="policy.txt")

bot.serve(host="127.0.0.1", port=8000)
```

Embed on any page:

```html
<script src="http://127.0.0.1:8000/widget.js"></script>
<script>
  AgentChatWidget.init({
    apiUrl: "http://127.0.0.1:8000",
    title: "Acme Support",
    position: "bottom-right",
  });
</script>
```

## Dummy landing example

After install:

```bash
# from a clone, or copy examples/dummy-landing into your project
cd examples/dummy-landing
python app.py
# open index.html in a browser (or serve it with any static file server)
```

See [`examples/dummy-landing/README.md`](examples/dummy-landing/README.md).

## Full-featured demo

[`examples/demo_app.py`](examples/demo_app.py) enables billing MCP + HITL approvals. Manager queue: `http://127.0.0.1:8000/admin`.

## API surface

| Route | Description |
|-------|-------------|
| `POST /chat/stream` | SSE chat stream |
| `POST /ingest` | Ingest URLs / YouTube / text JSON |
| `POST /ingest/pdf` | Upload a PDF |
| `GET /config` | Widget theme/config |
| `GET /widget.js` | Embeddable chat widget |
| `GET /admin` | Approval dashboard (HITL) |
| `GET /approvals` | Pending interrupts |
| `POST /approvals/{thread_id}/resume` | Approve / reject |

## Development

```bash
uv sync --extra dev
uv run pytest
```
