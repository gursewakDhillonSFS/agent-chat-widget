"""Chroma vector store with local HuggingFace embeddings and text chunking."""

from __future__ import annotations

from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from agent_chat_widget.ingestion.loaders import load_pdf, load_text, load_url, load_youtube


class KnowledgeBase:
    """Manages document chunking, local embeddings, and Chroma persistence."""

    def __init__(
        self,
        persist_directory: str = ".chroma_db",
        collection_name: str = "agent_chat_kb",
        embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2",
        chunk_size: int = 800,
        chunk_overlap: int = 120,
    ) -> None:
        self.persist_directory = persist_directory
        self.collection_name = collection_name
        self.embedding_model = embedding_model
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""],
        )
        self._embeddings: HuggingFaceEmbeddings | None = None
        self._store: Chroma | None = None

    @property
    def embeddings(self) -> HuggingFaceEmbeddings:
        if self._embeddings is None:
            self._embeddings = HuggingFaceEmbeddings(model_name=self.embedding_model)
        return self._embeddings

    @property
    def store(self) -> Chroma:
        if self._store is None:
            Path(self.persist_directory).mkdir(parents=True, exist_ok=True)
            self._store = Chroma(
                collection_name=self.collection_name,
                embedding_function=self.embeddings,
                persist_directory=self.persist_directory,
            )
        return self._store

    def add_documents(self, documents: list[Document]) -> int:
        """Split and index documents into Chroma. Returns number of chunks added."""
        if not documents:
            return 0
        chunks = self.splitter.split_documents(documents)
        if not chunks:
            return 0
        self.store.add_documents(chunks)
        return len(chunks)

    def ingest_pdf(self, file_path: str | Path) -> int:
        return self.add_documents(load_pdf(file_path))

    def ingest_url(self, url: str) -> int:
        return self.add_documents(load_url(url))

    def ingest_youtube(self, url_or_id: str) -> int:
        return self.add_documents(load_youtube(url_or_id))

    def ingest_text(self, text: str, source: str = "inline") -> int:
        return self.add_documents(load_text(text, source=source))

    def search(self, query: str, k: int = 4) -> list[Document]:
        """Retrieve top-k relevant document chunks."""
        return self.store.similarity_search(query, k=k)
