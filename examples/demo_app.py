"""Minimal runnable demo showing how to configure and serve AgentChatBot."""

from agent_chat_widget import AgentChatBot, ApprovalConfig, BotConfig, ThemeConfig

bot = AgentChatBot(
    config=BotConfig(
        title="Acme Support",
        subtitle="Docs, Live Web Search & Billing",
        welcome_message="Hi! Ask about our refund policy, search the web, or check order ORD-1002.",
        icon="🤖",
        theme=ThemeConfig(primary_color="#2563eb"),
        approval=ApprovalConfig(enabled=True, refund_threshold=50.0),
    )
)

# Seed sample product/policy knowledge into Chroma (you can also call ingest_pdfs/ingest_urls/ingest_youtube)
bot.ingest_text(
    "Acme Refund Policy: Customers can request a full refund within 30 days of purchase. "
    "Refunds up to $50 are processed automatically. Refunds above $50 require manager approval.",
    source="refund_policy.txt",
)

if __name__ == "__main__":
    bot.serve(host="127.0.0.1", port=8000)
