"""End-to-end verification tests for agent-chat-widget."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.types import Command

from agent_chat_widget import AgentChatBot, ApprovalConfig, BotConfig, ThemeConfig
from agent_chat_widget.agent.state import AgentState
from agent_chat_widget.agent.tools import load_mcp_billing_tools
from agent_chat_widget.ingestion.loaders import _extract_youtube_video_id, load_text


def test_youtube_id_extraction() -> None:
    assert _extract_youtube_video_id("dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert _extract_youtube_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert _extract_youtube_video_id("https://youtu.be/dQw4w9WgXcQ?t=42") == "dQw4w9WgXcQ"


def test_load_text() -> None:
    docs = load_text("Refunds are allowed within 30 days.", source="policy.txt")
    assert len(docs) == 1
    assert docs[0].metadata["source"] == "policy.txt"


@pytest.mark.asyncio
async def test_mcp_billing_tools_and_hitl_interrupt(tmp_path: Path) -> None:
    """Verify FastMCP SQLite billing tools and interrupt()/Command(resume) approval gate."""
    db_path = str(tmp_path / "billing.db")
    tools = await load_mcp_billing_tools(
        approval_config=ApprovalConfig(enabled=True, refund_threshold=50.0),
        billing_db_path=db_path,
    )
    tool_map = {t.name: t for t in tools}
    assert {"get_order", "list_orders", "process_refund"}.issubset(tool_map.keys())

    # 1. Read order via MCP
    order_raw = await tool_map["get_order"].ainvoke({"order_id": "ORD-1002"})
    order_str = order_raw if isinstance(order_raw, str) else order_raw[0]["text"]
    order = json.loads(order_str)
    assert order["order_id"] == "ORD-1002"
    assert order["amount"] == 149.0

    # 2. Verify interrupt() pauses when refund > $50 and resumes cleanly on approval
    call_count = {"n": 0}

    def fake_agent(state: AgentState):
        call_count["n"] += 1
        if call_count["n"] == 1:
            return {
                "messages": [
                    AIMessage(
                        content="",
                        tool_calls=[
                            {
                                "id": "call_refund_1",
                                "name": "process_refund",
                                "args": {
                                    "order_id": "ORD-1002",
                                    "amount": 149.0,
                                    "reason": "Duplicate purchase",
                                },
                            }
                        ],
                    )
                ]
            }
        return {"messages": [AIMessage(content="Refund completed after approval.")]}

    builder = StateGraph(AgentState)
    builder.add_node("agent", fake_agent)
    builder.add_node("tools", ToolNode(tools))
    builder.add_edge(START, "agent")
    builder.add_conditional_edges("agent", tools_condition, {"tools": "tools", END: END})
    builder.add_edge("tools", "agent")
    graph = builder.compile(checkpointer=MemorySaver())

    cfg = {"configurable": {"thread_id": "hitl_test_1"}}
    await graph.ainvoke(
        {"messages": [], "category": "action", "customer_id": "cust_1", "thread_id": "hitl_test_1"},
        config=cfg,
    )

    snapshot = await graph.aget_state(cfg)
    interrupts = [intr.value for task in snapshot.tasks for intr in task.interrupts]
    assert len(interrupts) == 1
    assert interrupts[0]["action"] == "process_refund"
    assert interrupts[0]["amount"] == 149.0

    # Resume with manager approval
    resumed = await graph.ainvoke(
        Command(resume={"approved": True, "note": "Verified with customer"}),
        config=cfg,
    )
    assert resumed["messages"][-1].content == "Refund completed after approval."

    # Confirm SQLite DB was updated by MCP process_refund
    updated_raw = await tool_map["get_order"].ainvoke({"order_id": "ORD-1002"})
    updated_str = updated_raw if isinstance(updated_raw, str) else updated_raw[0]["text"]
    updated = json.loads(updated_str)
    assert updated["status"] == "refunded"
    assert updated["refunded_amount"] == 149.0


@pytest.mark.asyncio
async def test_fastapi_endpoints_and_static_assets(tmp_path: Path) -> None:
    """Verify FastAPI /health, /config, /widget.js, /admin, and /approvals routes."""
    bot = AgentChatBot(
        config=BotConfig(
            title="Test Bot",
            persist_directory=str(tmp_path / "chroma"),
            billing_db_path=str(tmp_path / "billing.db"),
            theme=ThemeConfig(primary_color="#10b981"),
        )
    )

    transport = ASGITransport(app=bot.app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        r_health = await client.get("/health")
        assert r_health.status_code == 200
        assert r_health.json() == {"status": "ok"}

        r_cfg = await client.get("/config")
        assert r_cfg.status_code == 200
        assert r_cfg.json()["title"] == "Test Bot"
        assert r_cfg.json()["theme"]["primaryColor"] == "#10b981"

        r_widget = await client.get("/widget.js")
        assert r_widget.status_code == 200
        assert "AgentChatWidget" in r_widget.text
        assert "attachShadow" in r_widget.text

        r_admin = await client.get("/admin")
        assert r_admin.status_code == 200
        assert "Approval Queue" in r_admin.text

        r_approvals = await client.get("/approvals")
        assert r_approvals.status_code == 200
        assert r_approvals.json() == {"pending": []}
