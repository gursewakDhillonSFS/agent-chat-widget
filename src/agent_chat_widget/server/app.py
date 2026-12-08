"""FastAPI application providing SSE chat streaming, ingestion, HITL approvals, and widget assets."""

from __future__ import annotations

import json
import tempfile
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from agent_chat_widget.agent.graph import MultiAgentEngine
from agent_chat_widget.config import BotConfig
from agent_chat_widget.ingestion.vectorstore import KnowledgeBase

STATIC_DIR = Path(__file__).resolve().parent / "static"


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    thread_id: str | None = None
    customer_id: str = "cust_1"


class IngestRequest(BaseModel):
    urls: list[str] = Field(default_factory=list)
    youtube_urls: list[str] = Field(default_factory=list)
    texts: list[str] = Field(default_factory=list)


class ResumeApprovalRequest(BaseModel):
    approved: bool
    note: str = ""


def create_app(
    config: BotConfig,
    knowledge_base: KnowledgeBase,
    engine: MultiAgentEngine,
) -> FastAPI:
    """Create the configured FastAPI application."""

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        await engine.initialize()
        yield

    app = FastAPI(
        title=config.title,
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/config")
    async def get_widget_config() -> dict[str, Any]:
        return {
            "title": config.title,
            "subtitle": config.subtitle,
            "welcomeMessage": config.welcome_message,
            "placeholder": config.placeholder,
            "icon": config.icon,
            "position": config.position,
            "theme": {
                "primaryColor": config.theme.primary_color,
                "primaryTextColor": config.theme.primary_text_color,
                "backgroundColor": config.theme.background_color,
                "surfaceColor": config.theme.surface_color,
                "textColor": config.theme.text_color,
                "borderRadius": config.theme.border_radius,
                "fontFamily": config.theme.font_family,
            },
        }

    @app.get("/widget.js")
    async def serve_widget_js() -> FileResponse:
        widget_path = STATIC_DIR / "widget.js"
        if not widget_path.exists():
            raise HTTPException(status_code=404, detail="widget.js not found")
        return FileResponse(widget_path, media_type="application/javascript")

    @app.get("/admin")
    async def serve_admin_html() -> FileResponse:
        admin_path = STATIC_DIR / "admin.html"
        if not admin_path.exists():
            raise HTTPException(status_code=404, detail="admin.html not found")
        return FileResponse(admin_path, media_type="text/html")

    @app.post("/chat/stream")
    async def chat_stream(req: ChatRequest) -> StreamingResponse:
        thread_id = req.thread_id or f"thread_{uuid.uuid4().hex[:10]}"

        async def event_generator():
            yield f"data: {json.dumps({'type': 'meta', 'thread_id': thread_id})}\n\n"
            try:
                async for event in engine.astream_chat(
                    message=req.message,
                    thread_id=thread_id,
                    customer_id=req.customer_id,
                ):
                    yield f"data: {json.dumps(event)}\n\n"
            except Exception as exc:
                yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @app.post("/ingest")
    async def ingest_json(req: IngestRequest) -> dict[str, Any]:
        chunks_added = 0
        for url in req.urls:
            chunks_added += knowledge_base.ingest_url(url)
        for yt in req.youtube_urls:
            chunks_added += knowledge_base.ingest_youtube(yt)
        for text in req.texts:
            chunks_added += knowledge_base.ingest_text(text)
        return {"ok": True, "chunks_added": chunks_added}

    @app.post("/ingest/pdf")
    async def ingest_pdf(
        file: UploadFile = File(...),
        source_name: str | None = Form(default=None),
    ) -> dict[str, Any]:
        if not file.filename or not file.filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail="Please upload a .pdf file.")
        content = await file.read()
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=True) as tmp:
            tmp.write(content)
            tmp.flush()
            chunks = knowledge_base.ingest_pdf(tmp.name)
        return {
            "ok": True,
            "filename": source_name or file.filename,
            "chunks_added": chunks,
        }

    @app.get("/approvals")
    async def list_approvals() -> dict[str, Any]:
        pending = await engine.list_all_pending_approvals()
        return {"pending": pending}

    @app.post("/approvals/{thread_id}/resume")
    async def resume_approval(
        thread_id: str,
        req: ResumeApprovalRequest,
    ) -> JSONResponse:
        pending = await engine.get_pending_interrupts(thread_id)
        if not pending:
            raise HTTPException(
                status_code=404,
                detail=f"No pending approval interrupt found for thread '{thread_id}'.",
            )
        result = await engine.resume_approval(
            thread_id=thread_id,
            approved=req.approved,
            note=req.note,
        )
        return JSONResponse(result)

    return app
