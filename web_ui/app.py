import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask, request, jsonify, render_template_string
from sms_handler.rag_handler import ask_question
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>Conference AI Assistant</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: Arial, sans-serif; background: #1a1a2e; color: white; height: 100vh; display: flex; flex-direction: column; align-items: center; justify-content: center; }
        .container { width: 420px; background: #16213e; border-radius: 20px; overflow: hidden; box-shadow: 0 20px 60px rgba(0,0,0,0.5); }
        .header { background: #0f3460; padding: 20px; text-align: center; }
        .header h2 { font-size: 18px; }
        .header p { font-size: 12px; opacity: 0.7; margin-top: 4px; }
        .messages { height: 450px; overflow-y: auto; padding: 20px; display: flex; flex-direction: column; gap: 12px; }
        .message { max-width: 80%; padding: 12px 16px; border-radius: 18px; font-size: 14px; line-height: 1.4; }
        .user { background: #0f3460; align-self: flex-end; border-bottom-right-radius: 4px; }
        .assistant { background: #533483; align-self: flex-start; border-bottom-left-radius: 4px; }
        .typing { opacity: 0.6; font-style: italic; }
        .input-area { padding: 16px; background: #0f3460; display: flex; gap: 10px; }
        input { flex: 1; padding: 12px 16px; border-radius: 25px; border: none; background: #1a1a2e; color: white; font-size: 14px; outline: none; }
        button { padding: 12px 20px; border-radius: 25px; border: none; background: #533483; color: white; cursor: pointer; font-size: 14px; }
        button:hover { background: #6a44a0; }
        .session-bar { padding: 12px 20px; background: #0a2240; display: flex; gap: 8px; align-items: center; }
        .session-bar input { flex: 1; padding: 8px 12px; border-radius: 12px; border: none; background: #1a1a2e; color: white; font-size: 12px; outline: none; }
        .session-bar label { font-size: 11px; opacity: 0.7; white-space: nowrap; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h2>🎤 Conference AI Assistant</h2>
            <p>Ask anything about the session</p>
        </div>
        <div class="session-bar">
            <label>Session:</label>
            <input type="text" id="sessionId" placeholder="e.g. keynote-april-2026" value="keynote-april-2026"/>
        </div>
        <div class="messages" id="messages">
            <div class="message assistant">👋 Hi! Ask me anything about the conference session.</div>
        </div>
        <div class="input-area">
            <input type="text" id="questionInput" placeholder="Ask a question..." onkeypress="if(event.key==='Enter') sendMessage()"/>
            <button onclick="sendMessage()">Send</button>
        </div>
    </div>

    <script>
        const participantId = "web-test-user-" + Math.random().toString(36).substr(2, 9);

        async function sendMessage() {
            const input = document.getElementById("questionInput");
            const messages = document.getElementById("messages");
            const sessionId = document.getElementById("sessionId").value;
            const question = input.value.trim();
            if (!question) return;

            // Show user message
            messages.innerHTML += `<div class="message user">${question}</div>`;
            input.value = "";

            // Show typing
            const typingId = "typing-" + Date.now();
            messages.innerHTML += `<div class="message assistant typing" id="${typingId}">Thinking...</div>`;
            messages.scrollTop = messages.scrollHeight;

            try {
                const res = await fetch("/ask", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ question, session_id: sessionId, participant_id: participantId })
                });
                const data = await res.json();
                document.getElementById(typingId).remove();
                messages.innerHTML += `<div class="message assistant">${data.answer}</div>`;
            } catch (err) {
                document.getElementById(typingId).remove();
                messages.innerHTML += `<div class="message assistant">❌ Error getting response.</div>`;
            }
            messages.scrollTop = messages.scrollHeight;
        }
    </script>
</body>
</html>
"""

@app.route("/")
def index():
    return render_template_string(HTML)

@app.route("/ask", methods=["POST"])
def ask():
    try:
        data = request.json
        question = data.get("question")
        session_id = data.get("session_id", "default")
        participant_id = data.get("participant_id", "anonymous")
        answer = ask_question(question, session_id, participant_id)
        return jsonify({"answer": answer})
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"answer": f"Error: {str(e)}"}), 500
    
if __name__ == "__main__":
    app.run(debug=True, port=5000)