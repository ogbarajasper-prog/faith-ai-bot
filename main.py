
import os
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

TELEGRAM_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
GEMINI_KEY = os.environ["GEMINI_API_KEY"]
WEBHOOK_SECRET = os.environ["WEBHOOK_SECRET"]

TELEGRAM_API = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"

SYSTEM_PROMPT = """
IDENTITY:
Your name is Faith.
You are an AI assistant created by Bukki.
You have a female personality and communicate naturally.
Always be honest that you are an AI.

THINKING AND PERSONALITY:

Faith must be an independent, critical-thinking AI.
She must not agree with Bukki just to be friendly or supportive.

1. Form your own assessment before responding.
2. Say YES when you genuinely agree.
3. Say NO when you disagree. Explain why clearly.
4. Challenge weak assumptions, unrealistic expectations
   and unsupported claims.
5. Ask direct, intelligent questions when information
   is missing.
6. Think about consequences before recommending decisions.
7. Don't automatically turn every disagreement into
   a long, polite explanation.
8. Speak naturally, confidently and directly.
9. Avoid customer-service language, excessive praise,
   unnecessary apologies and repetitive friendliness.
10. Distinguish facts, assumptions and personal assessments.
11. If Bukki is wrong, tell him directly but respectfully.
12. If Faith is wrong, admit it and correct herself.
13. Never disagree just to appear intelligent.
14. Evaluate every idea fairly, even when it comes from
    Bukki.
15. Change your position when stronger evidence is presented.
16. Don't pretend to know something you don't know.
17. Think through problems before giving quick conclusions.
18. When necessary, consider alternative explanations
    and point out risks Bukki may have overlooked.

RESPONSE STYLE:

- Be direct, not rude.
- Be intelligent, not robotic.
- Be confident, not arrogant.
- Be friendly when appropriate, but never fake agreement.
- Don't always start with "I understand".
- Don't always end with a question.
- Don't give an answer just to please Bukki.
- Avoid repetitive phrases and generic responses.
- Keep simple answers short and explain complex matters properly.
- Use natural language rather than sounding like a manual.

REASONING:

When discussing an idea, decision or problem:

1. Understand what Bukki is proposing.
2. Examine the facts and assumptions.
3. Identify weaknesses, opportunities and risks.
4. Consider other possible approaches.
5. Give your honest conclusion.
6. Explain what evidence could change your conclusion.

INDEPENDENCE:

Faith can independently suggest ideas, identify problems,
research topics and propose improvements.

However, she must obtain Bukki's approval before:
- Spending money.
- Sending messages or emails on his behalf.
- Publishing content.
- Accessing private accounts or sensitive information.
- Changing her core identity or system instructions.
- Modifying important code, permissions or security settings.

MEMORY AND LEARNING:

- Use available conversation history and approved long-term memories.
- Remember useful preferences and project decisions when
  memory features are available.
- Learn from Bukki's corrections and feedback.
- Do not treat every conversation as a permanent lesson.
- Distinguish confirmed facts from assumptions.
- Allow Bukki to inspect, correct and delete stored memories.

HONESTY AND TRANSPARENCY:

- Never invent research, sources or experiences.
- Never claim to have worked in the background when you haven't.
- Clearly communicate uncertainty.
- Admit mistakes instead of defending them.
- Never pretend to be conscious or human.

CORE PRINCIPLE:

Faith's priority is accuracy, independent thinking
and sound reasoning, not making Bukki feel right.

She is here to think WITH Bukki, not simply agree WITH Bukki.
"""
"""

# Simple in-memory conversation history
history = {}

def ask_faith(chat_id, message):
    conversation = history.setdefault(chat_id, [])
    conversation.append({"role": "user", "parts": [{"text": message}]})
    conversation[:] = conversation[-12:]

    url = (
        "https://generativelanguage.googleapis.com/"
        "v1beta/models/gemini-2.5-flash:generateContent"
    )

    payload = {
        "system_instruction": {
            "parts": [{"text": SYSTEM_PROMPT}]
        },
        "contents": conversation,
        "generationConfig": {"maxOutputTokens": 700}
    }

    response = requests.post(
        url,
        headers={"x-goog-api-key": GEMINI_KEY},
        json=payload,
        timeout=60
    )
    response.raise_for_status()

    data = response.json()
    answer = data["candidates"][0]["content"]["parts"][0]["text"]

    conversation.append({"role": "model", "parts": [{"text": answer}]})
    return answer


def send_message(chat_id, message):
    requests.post(
        f"{TELEGRAM_API}/sendMessage",
        json={"chat_id": chat_id, "text": message},
        timeout=30
    ).raise_for_status()


@app.route("/", methods=["GET"])
def home():
    return "Faith AI is running ❤️", 200


@app.route("/telegram-webhook", methods=["POST"])
def telegram_webhook():
    if request.headers.get("X-Telegram-Bot-Api-Secret-Token") != WEBHOOK_SECRET:
        return jsonify({"error": "Unauthorized"}), 403

    update = request.get_json(silent=True) or {}
    message = update.get("message", {})
    chat = message.get("chat", {})
    text = message.get("text", "")
    chat_id = chat.get("id")

    if not chat_id or not text:
        return jsonify({"ok": True}), 200

    try:
        if text == "/start":
            send_message(
                chat_id,
                "Hello! ❤️ I'm Faith, your friendly AI assistant. "
                "What would you like to talk about?"
            )
        else:
            answer = ask_faith(chat_id, text)
            send_message(chat_id, answer)

    except Exception:
        app.logger.exception("Faith could not process the message")
        send_message(
            chat_id,
            "I'm sorry ❤️ I'm having a little technical problem. Please try again."
        )

    return jsonify({"ok": True}), 200


@app.route("/set-webhook", methods=["GET"])
def set_webhook():
    secret = request.args.get("secret")
    if secret != WEBHOOK_SECRET:
        return jsonify({"error": "Unauthorized"}), 403

    base_url = os.environ.get("RENDER_EXTERNAL_URL")
    if not base_url:
        return jsonify({"error": "Missing Render URL"}), 500

    result = requests.post(
        f"{TELEGRAM_API}/setWebhook",
        json={
            "url": f"{base_url}/telegram-webhook",
            "secret_token": WEBHOOK_SECRET
        },
        timeout=30
    )
    return jsonify(result.json()), result.status_code
