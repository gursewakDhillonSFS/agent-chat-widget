"""Public SDK facade for agent-chat-widget."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable

from dotenv import load_dotenv
from fastapi import FastAPI
from langchain_core.tools import BaseTool

from agent_chat_widget.agent.graph import MultiAgentEngine
from agent_chat_widget.config import ApprovalConfig, BotConfig, ThemeConfig
from agent_chat_widget.ingestion.vectorstore import KnowledgeBase
from agent_chat_widget.server.app import create_app


class AgentChatBot:
    """High-level SDK entry point for configuring, ingesting, and serving the chat widget."""

    def __init__(
        self,
        config: BotConfig | None = None,
        extra_tools: list[BaseTool] | None = None,
        dotenv_path: str | Path | None = None,
    ) -> None:
        load_dotenv(dotenv_path=dotenv_path)
        self._configure_observability()

        self.config = config or BotConfig()
        self.knowledge_base = KnowledgeBase(
            persist_directory=self.config.persist_directory,
            collection_name=self.config.collection_name,
            embedding_model=self.config.embedding_model,
        )
        self.engine = MultiAgentEngine(
            config=self.config,
            knowledge_base=self.knowledge_base,
            extra_tools=extra_tools,
        )
        self._app: FastAPI | None = None

    @staticmethod
    def _configure_observability() -> None:
        """Enable LangSmith tracing automatically when LANGSMITH_API_KEY is present."""
        if os.environ.get("LANGSMITH_API_KEY"):
            os.environ.setdefault("LANGSMITH_TRACING", "true")
            os.environ.setdefault("LANGSMITH_PROJECT", "agent-chat-widget")

    def ingest_pdfs(self, paths: Iterable[str | Path]) -> int:
        """Ingest one or more local PDF files into Chroma."""
        total = 0
        for p in paths:
            total += self.knowledge_base.ingest_pdf(p)
        return total

    def ingest_urls(self, urls: Iterable[str]) -> int:
        """Ingest one or more web URLs into Chroma."""
        total = 0
        for url in urls:
            total += self.knowledge_base.ingest_url(url)
        return total

    def ingest_youtube(self, urls_or_ids: Iterable[str]) -> int:
        """Ingest one or more YouTube video transcripts into Chroma."""
        total = 0
        for item in urls_or_ids:
            total += self.knowledge_base.ingest_youtube(item)
        return total

    def ingest_text(self, text: str, source: str = "inline") -> int:
        """Ingest raw text directly into Chroma."""
        return self.knowledge_base.ingest_text(text, source=source)

    @property
    def app(self) -> FastAPI:
        """Return the underlying FastAPI ASGI application."""
        if self._app is None:
            self._app = create_app(
                config=self.config,
                knowledge_base=self.knowledge_base,
                engine=self.engine,
            )
        return self._app

    def serve(self, host: str = "0.0.0.0", port: int = 8000) -> None:
        """Run the FastAPI server with uvicorn."""
        import uvicorn

        uvicorn.run(self.app, host=host, port=port)


__all__ = [
    "AgentChatBot",
    "ApprovalConfig",
    "BotConfig",
    "KnowledgeBase",
    "MultiAgentEngine",
    "ThemeConfig",
]
