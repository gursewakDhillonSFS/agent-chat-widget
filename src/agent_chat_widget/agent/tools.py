"""Tool builders for RAG retrieval, Tavily web search, Human-in-the-Loop, and MCP."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from langchain_core.tools import BaseTool, StructuredTool, tool
from langgraph.types import interrupt

from agent_chat_widget.config import ApprovalConfig
from agent_chat_widget.ingestion.vectorstore import KnowledgeBase


def build_rag_tool(kb: KnowledgeBase) -> BaseTool:
    """Create a RAG retrieval tool backed by the Chroma KnowledgeBase."""

    @tool("search_knowledge_base")
    def search_knowledge_base(query: str) -> str:
        """Search the ingested company knowledge base (PDFs, web pages, YouTube transcripts) for relevant answers."""
        docs = kb.search(query, k=4)
        if not docs:
            return "No relevant documents found in the knowledge base."
        formatted = []
        for idx, doc in enumerate(docs, start=1):
            source = doc.metadata.get("source", "unknown")
            formatted.append(f"[{idx}] (source: {source})\n{doc.page_content}")
        return "\n\n".join(formatted)

    return search_knowledge_base


def build_tavily_tool(enabled: bool = True) -> BaseTool | None:
    """Create a Tavily web search tool if enabled and TAVILY_API_KEY is configured."""
    if not enabled or not os.environ.get("TAVILY_API_KEY"):
        return None
    from langchain_tavily import TavilySearch

    return TavilySearch(max_results=3)


def build_human_approval_tool() -> BaseTool:
    """Create an explicit Human-in-the-Loop approval tool using LangGraph interrupt()."""

    @tool("request_human_approval")
    def request_human_approval(action: str, details: str, amount: float = 0.0) -> str:
        """Pause execution and request approval from a human manager before performing a sensitive action."""
        decision = interrupt(
            {
                "action": action,
                "amount": amount,
                "reason": details,
            }
        )
        return json.dumps(decision)

    return request_human_approval


def _wrap_refund_tool_with_approval(
    refund_tool: BaseTool,
    approval_config: ApprovalConfig,
) -> BaseTool:
    """Wrap the MCP process_refund tool so amounts above refund_threshold trigger interrupt()."""

    async def _guarded_process_refund(
        order_id: str,
        amount: float,
        reason: str = "Customer request",
    ) -> Any:
        if approval_config.enabled and float(amount) > approval_config.refund_threshold:
            decision = interrupt(
                {
                    "action": "process_refund",
                    "order_id": order_id,
                    "amount": float(amount),
                    "reason": reason,
                    "threshold": approval_config.refund_threshold,
                }
            )
            approved = False
            note = ""
            if isinstance(decision, dict):
                approved = bool(decision.get("approved", False))
                note = str(decision.get("note", ""))
            elif isinstance(decision, bool):
                approved = decision

            if not approved:
                return json.dumps(
                    {
                        "ok": False,
                        "status": "rejected_by_human",
                        "order_id": order_id,
                        "amount": float(amount),
                        "note": note or "Manager declined the refund request.",
                    }
                )

        return await refund_tool.ainvoke(
            {"order_id": order_id, "amount": float(amount), "reason": reason}
        )

    return StructuredTool.from_function(
        coroutine=_guarded_process_refund,
        name=refund_tool.name,
        description=(
            f"{refund_tool.description} "
            f"(Note: refunds above ${approval_config.refund_threshold:.2f} automatically pause for manager approval.)"
        ),
        args_schema=refund_tool.args_schema,
    )


async def load_mcp_billing_tools(
    approval_config: ApprovalConfig,
    billing_db_path: str | None = None,
) -> list[BaseTool]:
    """Load tools from the built-in FastMCP billing server via langchain-mcp-adapters."""
    from langchain_mcp_adapters.client import MultiServerMCPClient

    server_script = str(
        Path(__file__).resolve().parent.parent / "mcp_server" / "billing_server.py"
    )
    env = dict(os.environ)
    if billing_db_path:
        env["AGENT_CHAT_BILLING_DB"] = billing_db_path

    client = MultiServerMCPClient(
        {
            "billing": {
                "command": sys.executable,
                "args": [server_script],
                "transport": "stdio",
                "env": env,
            }
        }
    )
    raw_tools = await client.get_tools()
    wrapped: list[BaseTool] = []
    for t in raw_tools:
        if t.name == "process_refund":
            wrapped.append(_wrap_refund_tool_with_approval(t, approval_config))
        else:
            wrapped.append(t)
    return wrapped
