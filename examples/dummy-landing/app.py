"""Dummy landing-page backend: docs FAQ only (no MCP billing / web search)."""

from pathlib import Path

from agent_chat_widget import AgentChatBot, BotConfig, ThemeConfig

SAMPLE_DOCS = """
Acme Cloud FAQ

What is Acme Cloud?
Acme Cloud is a simple project management platform for small teams.

How much does it cost?
The Starter plan is $29/month. The Pro plan is $79/month per workspace.

What is your refund policy?
Customers can request a full refund within 30 days of purchase.
Contact support@acme.example with your order ID.

How do I reset my password?
Open Settings → Security → Reset Password, or use the "Forgot password" link on the login page.

Do you offer SSO?
SSO (SAML) is available on the Pro plan.
""".strip()

bot = AgentChatBot(
    config=BotConfig(
        title="Acme Support",
        subtitle="Ask about pricing, refunds, and getting started",
        welcome_message="Hi! Ask me anything about Acme Cloud — pricing, refunds, SSO, and more.",
        icon="💬",
        theme=ThemeConfig(primary_color="#2563eb"),
        enable_mcp_billing=False,
        enable_web_search=False,
        persist_directory=str(Path(__file__).resolve().parent / ".chroma_db"),
    )
)

# Seed local FAQ knowledge (swap for bot.ingest_urls([...]) or bot.ingest_pdfs([...]))
bot.ingest_text(SAMPLE_DOCS, source="acme_faq.txt")

if __name__ == "__main__":
    print("Serving widget API on http://127.0.0.1:8000")
    print("Open index.html in this folder (or any host page that loads /widget.js).")
    bot.serve(host="127.0.0.1", port=8000)
