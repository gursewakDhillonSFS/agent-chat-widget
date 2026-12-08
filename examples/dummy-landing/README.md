# Dummy landing page

Minimal consumer of `agent-chat-widget`: install the package, ingest FAQ text, embed the widget.

## Prerequisites

```bash
pip install "git+https://github.com/gursewakDhillonSFS/agent-chat-widget.git"
```

Set `GROQ_API_KEY` in the environment or a `.env` file in this directory / project root.

## Run

```bash
python app.py
```

Then open `index.html` in a browser (double-click, or `python -m http.server 5500` in this folder and visit `http://127.0.0.1:5500`).

Point `app.py` at your own docs with `bot.ingest_urls([...])` or `bot.ingest_pdfs([...])` instead of the built-in sample FAQ.
