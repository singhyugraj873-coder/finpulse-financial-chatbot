from __future__ import annotations

from flask import Flask, jsonify, render_template_string, request

from chatbot_engine import FinancialChatbot, SAMPLE_QUERIES

app = Flask(__name__)
sessions: dict[str, FinancialChatbot] = {}

HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>FinPulse Financial Chatbot</title>
  <style>
    :root { --bg:#0f172a; --card:#1e293b; --muted:#94a3b8; --accent:#10b981; --user:#2563eb; --text:#f8fafc; }
    * { box-sizing: border-box; font-family: system-ui, -apple-system, sans-serif; }
    body { margin:0; background:var(--bg); color:var(--text); display:flex; justify-content:center; min-height:100vh; padding:24px; }
    .shell { width:100%; max-width:860px; display:flex; flex-direction:column; gap:14px; }
    header { background:var(--card); padding:16px 20px; border-radius:14px; display:flex; justify-content:space-between; align-items:center; border:1px solid #334155; }
    header h1 { margin:0; font-size:1.15rem; }
    header p { margin:4px 0 0; font-size:0.85rem; color:var(--muted); }
    .chips { display:flex; flex-wrap:wrap; gap:8px; }
    .chip { background:#1e293b; color:#cbd5e1; border:1px solid #334155; border-radius:999px; padding:6px 12px; font-size:0.8rem; cursor:pointer; }
    .chip:hover { border-color:var(--accent); color:white; }
    .chat { background:var(--card); border:1px solid #334155; border-radius:14px; padding:18px; height:430px; overflow-y:auto; display:flex; flex-direction:column; gap:12px; }
    .msg { max-width:85%; padding:10px 14px; border-radius:12px; white-space:pre-wrap; line-height:1.45; font-size:0.93rem; }
    .user { align-self:flex-end; background:var(--user); color:#fff; }
    .bot { align-self:flex-start; background:#0f172a; border:1px solid #334155; color:#e2e8f0; }
    form { display:flex; gap:10px; }
    input[type=text] { flex:1; padding:12px 14px; border-radius:10px; border:1px solid #334155; background:var(--card); color:var(--text); font-size:0.95rem; }
    button.send { padding:0 20px; border-radius:10px; border:none; background:var(--accent); color:#052e16; font-weight:700; cursor:pointer; }
    button.reset { background:transparent; color:#cbd5e1; border:1px solid #475569; padding:6px 12px; border-radius:8px; cursor:pointer; }
  </style>
</head>
<body>
  <div class="shell">
    <header>
      <div>
        <h1>FinPulse — 10-K Financial Chatbot</h1>
        <p>Microsoft, Apple & Tesla (FY2023–FY2025) • Grounded rule-based analysis</p>
      </div>
      <button class="reset" onclick="sendQuery('reset')">Reset Context</button>
    </header>

    <div class="chips">
      {% for q in prompts %}
        <button class="chip" onclick="sendQuery({{ q|tojson }})">{{ q }}</button>
      {% endfor %}
    </div>

    <div id="chat" class="chat">
      <div class="msg bot">Hello! Ask about revenue, net income, YoY growth, CAGR, profit margins, balance sheets, or company comparisons.</div>
    </div>

    <form id="form">
      <input id="input" type="text" placeholder="Ask e.g. How has net income changed over the last year?" autocomplete="off" />
      <button class="send" type="submit">Send</button>
    </form>
  </div>

  <script>
    const clientId = Math.random().toString(36).slice(2);
    const chat = document.getElementById("chat");
    const input = document.getElementById("input");

    function addMessage(text, role) {
      const div = document.createElement("div");
      div.className = "msg " + role;
      div.textContent = text;
      chat.appendChild(div);
      chat.scrollTop = chat.scrollHeight;
    }

    async function sendQuery(text) {
      const query = text.trim();
      if (!query) return;
      addMessage(query, "user");
      input.value = "";
      try {
        const res = await fetch("/api/chat", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({client_id: clientId, message: query})
        });
        const data = await res.json();
        addMessage(data.reply, "bot");
      } catch (err) {
        addMessage("Connection error. Ensure app.py is still running.", "bot");
      }
    }

    document.getElementById("form").addEventListener("submit", (e) => {
      e.preventDefault();
      sendQuery(input.value);
    });
  </script>
</body>
</html>
"""


def get_bot(client_id: str) -> FinancialChatbot:
    if client_id not in sessions:
        sessions[client_id] = FinancialChatbot()
    return sessions[client_id]


@app.get("/")
def index() -> str:
    return render_template_string(HTML_TEMPLATE, prompts=SAMPLE_QUERIES[:5])


@app.post("/api/chat")
def chat_api():
    payload = request.get_json(silent=True) or {}
    client_id = str(payload.get("client_id", "default"))[:64]
    message = str(payload.get("message", ""))
    reply = get_bot(client_id).ask(message)
    return jsonify({"reply": reply})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
