"""Loaders for PDF files, web URLs, YouTube transcripts, and raw text."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import requests
from bs4 import BeautifulSoup
from langchain_core.documents import Document
from pypdf import PdfReader


def load_pdf(file_path: str | Path) -> list[Document]:
    """Extract text page-by-page from a local PDF file."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"PDF file not found: {path}")

    reader = PdfReader(str(path))
    docs: list[Document] = []
    for idx, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            docs.append(
                Document(
                    page_content=text,
                    metadata={
                        "source": str(path.name),
                        "source_type": "pdf",
                        "page": idx,
                    },
                )
            )
    return docs


def load_url(url: str, timeout: int = 15) -> list[Document]:
    """Fetch a web page and extract clean readable text."""
    headers = {"User-Agent": "agent-chat-widget/0.1 (+https://github.com/agent-chat-widget)"}
    response = requests.get(url, headers=headers, timeout=timeout)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(["script", "style", "noscript", "header", "footer", "nav"]):
        tag.decompose()

    title = soup.title.string.strip() if soup.title and soup.title.string else url
    lines = [line.strip() for line in soup.get_text(separator="\n").splitlines()]
    text = "\n".join(line for line in lines if line)

    if not text:
        return []

    return [
        Document(
            page_content=text,
            metadata={
                "source": url,
                "source_type": "url",
                "title": title,
            },
        )
    ]


def _extract_youtube_video_id(url_or_id: str) -> str:
    """Extract the 11-character YouTube video ID from a URL or raw ID."""
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", url_or_id):
        return url_or_id

    parsed = urlparse(url_or_id)
    if parsed.hostname in {"youtu.be", "www.youtu.be"}:
        return parsed.path.lstrip("/").split("/")[0]

    if parsed.hostname and "youtube.com" in parsed.hostname:
        if parsed.path == "/watch":
            video_id = parse_qs(parsed.query).get("v", [None])[0]
            if video_id:
                return video_id
        for prefix in ("/embed/", "/shorts/", "/live/"):
            if parsed.path.startswith(prefix):
                return parsed.path[len(prefix) :].split("/")[0]

    raise ValueError(f"Could not extract YouTube video ID from: {url_or_id}")


def load_youtube(url_or_id: str, languages: list[str] | None = None) -> list[Document]:
    """Fetch the transcript of a YouTube video using youtube-transcript-api."""
    from youtube_transcript_api import YouTubeTranscriptApi

    video_id = _extract_youtube_video_id(url_or_id)
    langs = languages or ["en"]

    api = YouTubeTranscriptApi()
    if hasattr(api, "fetch"):
        fetched = api.fetch(video_id, languages=langs)
        snippets = [snippet.text for snippet in fetched]
    else:
        # Compatibility fallback for older youtube-transcript-api versions
        transcript = YouTubeTranscriptApi.get_transcript(video_id, languages=langs)
        snippets = [item["text"] for item in transcript]

    text = " ".join(s.strip() for s in snippets if s and s.strip())
    if not text:
        return []

    return [
        Document(
            page_content=text,
            metadata={
                "source": f"https://www.youtube.com/watch?v={video_id}",
                "source_type": "youtube",
                "video_id": video_id,
            },
        )
    ]


def load_text(text: str, source: str = "inline") -> list[Document]:
    """Wrap raw text as a Document for ingestion."""
    cleaned = text.strip()
    if not cleaned:
        return []
    return [
        Document(
            page_content=cleaned,
            metadata={"source": source, "source_type": "text"},
        )
    ]
