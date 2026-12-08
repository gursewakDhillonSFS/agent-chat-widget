"""Configuration models for AgentChatWidget SDK."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


class ThemeConfig(BaseModel):
    """Visual styling for the Shadow DOM chat widget."""

    primary_color: str = Field(default="#2563eb", description="Primary accent color (hex/CSS).")
    primary_text_color: str = Field(default="#ffffff", description="Text color on primary surfaces.")
    background_color: str = Field(default="#ffffff", description="Chat panel background color.")
    surface_color: str = Field(default="#f3f4f6", description="Assistant bubble and secondary surface color.")
    text_color: str = Field(default="#111827", description="Primary body text color.")
    border_radius: str = Field(default="16px", description="Corner radius for the chat panel.")
    font_family: str = Field(
        default="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
        description="Font stack inside the widget.",
    )


class ApprovalConfig(BaseModel):
    """Human-in-the-Loop approval policy for sensitive actions."""

    enabled: bool = Field(default=True, description="Whether to require human approval for risky actions.")
    refund_threshold: float = Field(
        default=50.0,
        ge=0.0,
        description="Refund amounts strictly greater than this value pause for human approval.",
    )


class BotConfig(BaseModel):
    """Top-level configuration for AgentChatBot and the embedded widget."""

    title: str = Field(default="AI Support Assistant", description="Widget header title.")
    subtitle: str = Field(default="Ask me anything or manage your orders", description="Widget header subtitle.")
    welcome_message: str = Field(
        default="Hi! I can answer questions from our docs, search the web, or help with orders & refunds.",
        description="Initial greeting shown when the widget opens.",
    )
    placeholder: str = Field(default="Type your message...", description="Chat input placeholder.")
    icon: str = Field(default="💬", description="Launcher button icon (emoji, text, or image URL).")
    position: Literal["bottom-right", "bottom-left"] = Field(
        default="bottom-right",
        description="Corner where the floating launcher appears.",
    )
    model: str = Field(
        default="groq:openai/gpt-oss-20b",
        description="LangChain init_chat_model identifier (e.g. 'groq:openai/gpt-oss-20b', 'openai:gpt-4o-mini').",
    )
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    embedding_model: str = Field(
        default="sentence-transformers/all-MiniLM-L6-v2",
        description="Local HuggingFace embedding model name.",
    )
    persist_directory: str = Field(
        default=".chroma_db",
        description="Directory where Chroma persists embeddings.",
    )
    collection_name: str = Field(default="agent_chat_kb", description="Chroma collection name.")
    enable_web_search: bool = Field(
        default=True,
        description="Enable Tavily web search when TAVILY_API_KEY is set.",
    )
    enable_mcp_billing: bool = Field(
        default=True,
        description="Enable the built-in SQLite FastMCP billing server.",
    )
    billing_db_path: str | None = Field(
        default=None,
        description="Optional path to SQLite DB for the sample billing MCP server.",
    )
    cors_origins: list[str] = Field(
        default_factory=lambda: ["*"],
        description="Allowed CORS origins for the FastAPI server.",
    )
    theme: ThemeConfig = Field(default_factory=ThemeConfig)
    approval: ApprovalConfig = Field(default_factory=ApprovalConfig)
