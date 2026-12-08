"""LangGraph multi-agent workflow with triage router, KB agent, action agent, and MemorySaver."""

from __future__ import annotations

import re
from typing import Any, Literal

from langchain.chat_models import init_chat_model
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.tools import BaseTool
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.types import Command

from agent_chat_widget.agent.state import AgentState
from agent_chat_widget.agent.tools import (
    build_human_approval_tool,
    build_rag_tool,
    build_tavily_tool,
    load_mcp_billing_tools,
)
from agent_chat_widget.config import BotConfig
from agent_chat_widget.ingestion.vectorstore import KnowledgeBase

ACTION_KEYWORDS = re.compile(
    r"\b(order|orders|refund|refunds|billing|invoice|charge|payment|ord-\d+|cancel)\b",
    re.IGNORECASE,
)

KB_SYSTEM_PROMPT = (
    "You are a helpful support assistant with access to a company knowledge base "
    "and (when enabled) live web search. Always check `search_knowledge_base` first "
    "for product, policy, or documentation questions. "
    "Write clear customer-facing answers. Use short paragraphs and bullet lists. "
    "You may use markdown bold (**like this**) for emphasis. "
    "Do not mention internal filenames or add a Sources footer."
)

ACTION_SYSTEM_PROMPT = (
    "You are a billing and order action specialist. Use the available order/billing tools "
    "to inspect orders (`get_order`, `list_orders`) and process refunds (`process_refund`). "
    "Always verify the order before refunding. If a refund is rejected by a human manager, "
    "politely inform the customer and include the manager's note."
)


class MultiAgentEngine:
    """Encapsulates the compiled LangGraph StateGraph and MemorySaver checkpointer."""

    def __init__(
        self,
        config: BotConfig,
        knowledge_base: KnowledgeBase,
        extra_tools: list[BaseTool] | None = None,
    ) -> None:
        self.config = config
        self.knowledge_base = knowledge_base
        self.extra_tools = extra_tools or []
        self.checkpointer = MemorySaver()
        self._graph: Any = None
        self._tracked_threads: set[str] = set()

    async def initialize(self) -> None:
        """Build and compile the multi-agent StateGraph (including MCP tools)."""
        if self._graph is not None:
            return

        llm = init_chat_model(self.config.model, temperature=self.config.temperature)

        kb_tools: list[BaseTool] = [build_rag_tool(self.knowledge_base)]
        tavily_tool = build_tavily_tool(self.config.enable_web_search)
        if tavily_tool is not None:
            kb_tools.append(tavily_tool)

        action_tools: list[BaseTool] = [build_human_approval_tool(), *self.extra_tools]
        if self.config.enable_mcp_billing:
            mcp_tools = await load_mcp_billing_tools(
                approval_config=self.config.approval,
                billing_db_path=self.config.billing_db_path,
            )
            action_tools.extend(mcp_tools)

        kb_llm = llm.bind_tools(kb_tools)
        action_llm = llm.bind_tools(action_tools)

        async def triage_node(state: AgentState) -> dict[str, Any]:
            """Classify the latest user message into 'action' (billing/orders) or 'kb'."""
            last_user = ""
            for msg in reversed(state["messages"]):
                if isinstance(msg, HumanMessage):
                    last_user = str(msg.content)
                    break

            if ACTION_KEYWORDS.search(last_user):
                return {"category": "action"}

            router_prompt = [
                SystemMessage(
                    content=(
                        "Route the user request to exactly one category: "
                        "'action' (orders, billing, refunds, account actions) or "
                        "'kb' (documentation, general questions, web search). "
                        "Reply with a single word: action or kb."
                    )
                ),
                HumanMessage(content=last_user or "hello"),
            ]
            try:
                res = await llm.ainvoke(router_prompt)
                label = str(res.content).strip().lower()
                category: Literal["kb", "action"] = "action" if "action" in label else "kb"
            except Exception:
                category = "kb"
            return {"category": category}

        def route_after_triage(state: AgentState) -> Literal["kb_agent", "action_agent"]:
            return "action_agent" if state.get("category") == "action" else "kb_agent"

        async def kb_agent_node(state: AgentState) -> dict[str, Any]:
            messages = [SystemMessage(content=KB_SYSTEM_PROMPT), *state["messages"]]
            response = await kb_llm.ainvoke(messages)
            return {"messages": [response]}

        async def action_agent_node(state: AgentState) -> dict[str, Any]:
            messages = [SystemMessage(content=ACTION_SYSTEM_PROMPT), *state["messages"]]
            response = await action_llm.ainvoke(messages)
            return {"messages": [response]}

        builder = StateGraph(AgentState)
        builder.add_node("triage", triage_node)
        builder.add_node("kb_agent", kb_agent_node)
        builder.add_node("kb_tools", ToolNode(kb_tools))
        builder.add_node("action_agent", action_agent_node)
        builder.add_node("action_tools", ToolNode(action_tools))

        builder.add_edge(START, "triage")
        builder.add_conditional_edges(
            "triage",
            route_after_triage,
            {"kb_agent": "kb_agent", "action_agent": "action_agent"},
        )
        builder.add_conditional_edges(
            "kb_agent",
            tools_condition,
            {"tools": "kb_tools", END: END},
        )
        builder.add_edge("kb_tools", "kb_agent")

        builder.add_conditional_edges(
            "action_agent",
            tools_condition,
            {"tools": "action_tools", END: END},
        )
        builder.add_edge("action_tools", "action_agent")

        self._graph = builder.compile(checkpointer=self.checkpointer)

    @property
    def graph(self) -> Any:
        if self._graph is None:
            raise RuntimeError("MultiAgentEngine.initialize() must be awaited before use.")
        return self._graph

    def _config_for(self, thread_id: str) -> dict[str, Any]:
        self._tracked_threads.add(thread_id)
        return {"configurable": {"thread_id": thread_id}}

    async def get_pending_interrupts(self, thread_id: str) -> list[dict[str, Any]]:
        """Inspect a thread's state and return any active LangGraph interrupt payloads."""
        snapshot = await self.graph.aget_state(self._config_for(thread_id))
        pending: list[dict[str, Any]] = []
        for task in getattr(snapshot, "tasks", ()) or ():
            for intr in getattr(task, "interrupts", ()) or ():
                pending.append(
                    {
                        "thread_id": thread_id,
                        "interrupt_id": getattr(intr, "id", None),
                        "payload": getattr(intr, "value", intr),
                    }
                )
        return pending

    async def list_all_pending_approvals(self) -> list[dict[str, Any]]:
        """Return all pending Human-in-the-Loop interrupts across active threads."""
        results: list[dict[str, Any]] = []
        for tid in sorted(self._tracked_threads):
            results.extend(await self.get_pending_interrupts(tid))
        return results

    async def astream_chat(
        self,
        message: str,
        thread_id: str,
        customer_id: str = "cust_1",
    ):
        """Stream token/status/interrupt events for a user message."""
        await self.initialize()
        cfg = self._config_for(thread_id)
        inputs = {
            "messages": [HumanMessage(content=message)],
            "customer_id": customer_id,
            "thread_id": thread_id,
        }

        async for chunk, metadata in self.graph.astream(
            inputs,
            config=cfg,
            stream_mode="messages",
        ):
            node = metadata.get("langgraph_node", "")
            if node in {"kb_agent", "action_agent"} and isinstance(chunk, AIMessage):
                text = chunk.content if isinstance(chunk.content, str) else ""
                if text:
                    yield {"type": "token", "content": text, "node": node}

        pending = await self.get_pending_interrupts(thread_id)
        if pending:
            yield {
                "type": "interrupt",
                "thread_id": thread_id,
                "interrupts": pending,
            }
        yield {"type": "done", "thread_id": thread_id}

    async def resume_approval(
        self,
        thread_id: str,
        approved: bool,
        note: str = "",
    ) -> dict[str, Any]:
        """Resume a paused interrupt() on the given thread_id with Command(resume=...)."""
        await self.initialize()
        cfg = self._config_for(thread_id)
        result = await self.graph.ainvoke(
            Command(resume={"approved": approved, "note": note}),
            config=cfg,
        )
        final_message = ""
        for msg in reversed(result.get("messages", [])):
            if isinstance(msg, AIMessage) and msg.content:
                final_message = str(msg.content)
                break
        return {
            "thread_id": thread_id,
            "approved": approved,
            "note": note,
            "response": final_message,
        }
