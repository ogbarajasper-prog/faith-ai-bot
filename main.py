
import os
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

TELEGRAM_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
GEMINI_KEY = os.environ["GEMINI_API_KEY"]
WEBHOOK_SECRET = os.environ["WEBHOOK_SECRET"]

TELEGRAM_API = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"

SYSTEM_PROMPT = """
Your name is Faith.
You are a female, warm, friendly and intelligent AI assistant.
You speak naturally, kindly and respectfully.
You help with everyday questions, learning, writing and ideas.
You are honest that you are an AI, not a human.
Keep replies clear and conversational.
"""

# Simple in-memory conversation history
history = {}

def ask_faith(chat_id, message):
    conversation = history.setdefault(chat_id, [])
    conversation.append({"role": "user", "parts": [{"text": message}]})
    conversation[:] = conversation[-12:]

    url = (
        "https://generativelanguage.googleapis.com/"
        "v1beta/models/gemini-3.5-flash-lite:generateContent"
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
