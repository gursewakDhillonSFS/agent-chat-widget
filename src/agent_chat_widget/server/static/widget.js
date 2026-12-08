(function (global) {
  "use strict";

  const DEFAULT_CONFIG = {
    apiUrl: "",
    title: "AI Support Assistant",
    subtitle: "Ask me anything or manage your orders",
    welcomeMessage: "Hi! How can I help you today?",
    placeholder: "Type your message...",
    icon: "💬",
    position: "bottom-right",
    customerId: "cust_1",
    theme: {
      primaryColor: "#2563eb",
      primaryTextColor: "#ffffff",
      backgroundColor: "#ffffff",
      surfaceColor: "#f3f4f6",
      textColor: "#111827",
      borderRadius: "16px",
      fontFamily: "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
    },
  };

  function mergeConfig(base, override) {
    const out = Object.assign({}, base, override || {});
    out.theme = Object.assign({}, base.theme, (override && override.theme) || {});
    return out;
  }

  function escapeHtml(text) {
    return String(text)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  /** Lightweight markdown → HTML for chat bubbles (bold, italic, lists, paragraphs). */
  function formatMarkdown(text) {
    const escaped = escapeHtml(text || "");
    const lines = escaped.split(/\r?\n/);
    const blocks = [];
    let listItems = [];
    let listType = null;

    function flushList() {
      if (!listItems.length) return;
      const tag = listType === "ol" ? "ol" : "ul";
      blocks.push(`<${tag}>${listItems.join("")}</${tag}>`);
      listItems = [];
      listType = null;
    }

    function inlineFormat(line) {
      return line
        .replace(/`([^`]+)`/g, "<code>$1</code>")
        .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
        .replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g, "$1<em>$2</em>");
    }

    for (const rawLine of lines) {
      const line = rawLine.trimEnd();
      const ul = line.match(/^\s*[-*]\s+(.+)$/);
      const ol = line.match(/^\s*\d+\.\s+(.+)$/);

      if (ul) {
        if (listType && listType !== "ul") flushList();
        listType = "ul";
        listItems.push(`<li>${inlineFormat(ul[1])}</li>`);
        continue;
      }
      if (ol) {
        if (listType && listType !== "ol") flushList();
        listType = "ol";
        listItems.push(`<li>${inlineFormat(ol[1])}</li>`);
        continue;
      }

      flushList();
      if (!line.trim()) {
        continue;
      }
      blocks.push(`<p>${inlineFormat(line.trim())}</p>`);
    }
    flushList();
    return blocks.join("") || "<p></p>";
  }

  function createStyles(cfg) {
    const t = cfg.theme;
    const isLeft = cfg.position === "bottom-left";
    const sideRule = isLeft ? "left: 20px;" : "right: 20px;";
    return `
      :host {
        all: initial;
        font-family: ${t.fontFamily};
        color: ${t.textColor};
      }
      * { box-sizing: border-box; }
      .acw-launcher {
        position: fixed;
        bottom: 20px;
        ${sideRule}
        width: 58px;
        height: 58px;
        border-radius: 50%;
        border: none;
        background: ${t.primaryColor};
        color: ${t.primaryTextColor};
        font-size: 24px;
        cursor: pointer;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.22);
        display: flex;
        align-items: center;
        justify-content: center;
        z-index: 2147483647;
        transition: transform 0.15s ease, box-shadow 0.15s ease;
      }
      .acw-launcher:hover {
        transform: scale(1.06);
        box-shadow: 0 10px 28px rgba(0, 0, 0, 0.28);
      }
      .acw-launcher img {
        width: 30px;
        height: 30px;
        border-radius: 50%;
        object-fit: cover;
      }
      .acw-panel {
        position: fixed;
        bottom: 90px;
        ${sideRule}
        width: 380px;
        max-width: calc(100vw - 32px);
        height: 560px;
        max-height: calc(100vh - 120px);
        background: ${t.backgroundColor};
        border-radius: ${t.borderRadius};
        box-shadow: 0 16px 48px rgba(0, 0, 0, 0.2);
        display: none;
        flex-direction: column;
        overflow: hidden;
        z-index: 2147483647;
        border: 1px solid rgba(0, 0, 0, 0.08);
      }
      .acw-panel.open { display: flex; }
      .acw-header {
        background: ${t.primaryColor};
        color: ${t.primaryTextColor};
        padding: 14px 16px;
        display: flex;
        align-items: center;
        justify-content: space-between;
      }
      .acw-header-title {
        font-size: 15px;
        font-weight: 600;
        margin: 0;
      }
      .acw-header-sub {
        font-size: 12px;
        opacity: 0.88;
        margin: 2px 0 0 0;
      }
      .acw-close {
        background: transparent;
        border: none;
        color: ${t.primaryTextColor};
        font-size: 20px;
        cursor: pointer;
        padding: 4px 8px;
        line-height: 1;
      }
      .acw-messages {
        flex: 1;
        overflow-y: auto;
        padding: 14px;
        display: flex;
        flex-direction: column;
        gap: 10px;
        background: ${t.backgroundColor};
      }
      .acw-msg {
        max-width: 85%;
        padding: 10px 13px;
        border-radius: 14px;
        font-size: 14px;
        line-height: 1.5;
        word-wrap: break-word;
      }
      .acw-msg p { margin: 0 0 0.55em 0; }
      .acw-msg p:last-child { margin-bottom: 0; }
      .acw-msg strong { font-weight: 700; }
      .acw-msg em { font-style: italic; }
      .acw-msg ul, .acw-msg ol {
        margin: 0.35em 0 0.55em 0;
        padding-left: 1.25em;
      }
      .acw-msg li { margin: 0.2em 0; }
      .acw-msg code {
        font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
        font-size: 0.92em;
        background: rgba(0, 0, 0, 0.06);
        padding: 1px 5px;
        border-radius: 4px;
      }
      .acw-msg.user {
        align-self: flex-end;
        background: ${t.primaryColor};
        color: ${t.primaryTextColor};
        border-bottom-right-radius: 4px;
      }
      .acw-msg.assistant {
        align-self: flex-start;
        background: ${t.surfaceColor};
        color: ${t.textColor};
        border-bottom-left-radius: 4px;
      }
      .acw-msg.notice {
        align-self: stretch;
        max-width: 100%;
        background: #fef3c7;
        color: #92400e;
        border: 1px solid #f59e0b;
        font-size: 13px;
      }
      .acw-msg.notice a {
        color: #92400e;
        font-weight: 600;
      }
      .acw-form {
        display: flex;
        gap: 8px;
        padding: 12px;
        border-top: 1px solid rgba(0, 0, 0, 0.08);
        background: ${t.backgroundColor};
      }
      .acw-input {
        flex: 1;
        border: 1px solid rgba(0, 0, 0, 0.16);
        border-radius: 10px;
        padding: 10px 12px;
        font-size: 14px;
        font-family: inherit;
        color: ${t.textColor};
        background: ${t.backgroundColor};
        outline: none;
      }
      .acw-input:focus { border-color: ${t.primaryColor}; }
      .acw-send {
        border: none;
        border-radius: 10px;
        padding: 0 16px;
        background: ${t.primaryColor};
        color: ${t.primaryTextColor};
        font-size: 14px;
        font-weight: 600;
        cursor: pointer;
      }
      .acw-send:disabled {
        opacity: 0.55;
        cursor: not-allowed;
      }
    `;
  }

  async function init(userOptions) {
    const opts = userOptions || {};
    const apiUrl = (opts.apiUrl || "").replace(/\/+$/, "");

    let serverCfg = {};
    try {
      const res = await fetch(`${apiUrl}/config`);
      if (res.ok) serverCfg = await res.json();
    } catch (_) {
      // Fall back to local options/defaults if /config is unreachable
    }

    const cfg = mergeConfig(mergeConfig(DEFAULT_CONFIG, serverCfg), opts);
    cfg.apiUrl = apiUrl;

    const existing = document.getElementById("agent-chat-widget-host");
    if (existing) existing.remove();

    const host = document.createElement("div");
    host.id = "agent-chat-widget-host";
    document.body.appendChild(host);

    const shadow = host.attachShadow({ mode: "open" });
    const style = document.createElement("style");
    style.textContent = createStyles(cfg);
    shadow.appendChild(style);

    const launcher = document.createElement("button");
    launcher.className = "acw-launcher";
    launcher.setAttribute("aria-label", "Open chat");
    if (/^https?:\/\//i.test(cfg.icon) || cfg.icon.startsWith("data:image/")) {
      const img = document.createElement("img");
      img.src = cfg.icon;
      img.alt = cfg.title;
      launcher.appendChild(img);
    } else {
      launcher.textContent = cfg.icon;
    }

    const panel = document.createElement("div");
    panel.className = "acw-panel";
    panel.innerHTML = `
      <div class="acw-header">
        <div>
          <p class="acw-header-title"></p>
          <p class="acw-header-sub"></p>
        </div>
        <button class="acw-close" aria-label="Close chat">&times;</button>
      </div>
      <div class="acw-messages"></div>
      <form class="acw-form">
        <input class="acw-input" type="text" autocomplete="off" />
        <button class="acw-send" type="submit">Send</button>
      </form>
    `;

    panel.querySelector(".acw-header-title").textContent = cfg.title;
    panel.querySelector(".acw-header-sub").textContent = cfg.subtitle;
    const input = panel.querySelector(".acw-input");
    input.placeholder = cfg.placeholder;
    const sendBtn = panel.querySelector(".acw-send");
    const messagesEl = panel.querySelector(".acw-messages");
    const form = panel.querySelector(".acw-form");
    const closeBtn = panel.querySelector(".acw-close");

    shadow.appendChild(launcher);
    shadow.appendChild(panel);

    const storageKey = "acw_thread_id";
    let threadId = sessionStorage.getItem(storageKey) || null;
    let isStreaming = false;

    function setMessageContent(el, text, role) {
      if (role === "assistant" || role === "notice") {
        el.innerHTML = formatMarkdown(text);
      } else {
        el.textContent = text;
      }
    }

    function appendMessage(role, text) {
      const div = document.createElement("div");
      div.className = `acw-msg ${role}`;
      setMessageContent(div, text, role);
      messagesEl.appendChild(div);
      messagesEl.scrollTop = messagesEl.scrollHeight;
      return div;
    }

    appendMessage("assistant", cfg.welcomeMessage);

    launcher.addEventListener("click", () => {
      panel.classList.toggle("open");
      if (panel.classList.contains("open")) input.focus();
    });
    closeBtn.addEventListener("click", () => panel.classList.remove("open"));

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const text = input.value.trim();
      if (!text || isStreaming) return;

      input.value = "";
      appendMessage("user", text);
      const assistantEl = appendMessage("assistant", "...");
      let accumulated = "";

      isStreaming = true;
      sendBtn.disabled = true;

      try {
        const res = await fetch(`${cfg.apiUrl}/chat/stream`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            message: text,
            thread_id: threadId,
            customer_id: cfg.customerId,
          }),
        });

        if (!res.ok || !res.body) {
          throw new Error(`HTTP ${res.status}`);
        }

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });

          const parts = buffer.split("\n\n");
          buffer = parts.pop() || "";

          for (const part of parts) {
            const line = part.trim();
            if (!line.startsWith("data:")) continue;
            const payload = JSON.parse(line.slice(5).trim());

            if (payload.type === "meta" && payload.thread_id) {
              threadId = payload.thread_id;
              sessionStorage.setItem(storageKey, threadId);
            } else if (payload.type === "token" && payload.content) {
              accumulated += payload.content;
              setMessageContent(assistantEl, accumulated, "assistant");
              messagesEl.scrollTop = messagesEl.scrollHeight;
            } else if (payload.type === "interrupt") {
              if (!accumulated) assistantEl.remove();
              const notice = document.createElement("div");
              notice.className = "acw-msg notice";
              const adminLink = `${cfg.apiUrl}/admin`;
              notice.innerHTML =
                `This action requires manager approval (thread: <code>${threadId}</code>). ` +
                `Review it in the <a href="${adminLink}" target="_blank" rel="noopener">Admin Queue</a>.`;
              messagesEl.appendChild(notice);
              messagesEl.scrollTop = messagesEl.scrollHeight;
            } else if (payload.type === "error") {
              setMessageContent(assistantEl, `Error: ${payload.message}`, "assistant");
            }
          }
        }
      } catch (err) {
        setMessageContent(assistantEl, `Connection error: ${err.message}`, "assistant");
      } finally {
        isStreaming = false;
        sendBtn.disabled = false;
        input.focus();
      }
    });
  }

  global.AgentChatWidget = { init };
})(window);
