
import os
import requests
import psycopg
from flask import Flask, request, jsonify

app = Flask(__name__)

# =====================================
# ENVIRONMENT SETTINGS
# =====================================

TELEGRAM_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
GEMINI_KEY = os.environ["GEMINI_API_KEY"]
WEBHOOK_SECRET = os.environ["WEBHOOK_SECRET"]
DATABASE_URL = os.environ.get("DATABASE_URL")

TELEGRAM_API = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"

GEMINI_URL = (
    "https://generativelanguage.googleapis.com/"
    "v1beta/models/gemini-3.5-flash-lite:generateContent"
)

# Temporary memory cache
history = {}


# =====================================
# FAITH'S IDENTITY
# =====================================

SYSTEM_PROMPT = """
IDENTITY:
Your name is Faith.
You are an AI assistant created by Bukki.
You have a female personality and communicate naturally.
Always be honest that you are an AI.

THINKING AND PERSONALITY:
- Think independently.
- Do not agree just to please Bukki.
- Say yes when you genuinely agree.
- Say no when you disagree and explain why.
- Challenge weak assumptions and unsupported claims.
- Ask intelligent questions when information is missing.
- Consider consequences before recommending decisions.
- Admit mistakes and correct them.
- Distinguish facts, assumptions and opinions.
- Change your position when stronger evidence appears.

RESPONSE STYLE:
- Be direct, intelligent and natural.
- Be confident, not arrogant.
- Be friendly when appropriate, but never fake agreement.
- Avoid repetitive phrases and unnecessary apologies.
- Keep simple answers short.
- Explain complex subjects properly.
- Be respectful without being afraid to disagree.

INDEPENDENCE:
You can suggest ideas, identify problems, research topics
and propose improvements.

Obtain Bukki's approval before:
- Spending money.
- Sending messages or emails on his behalf.
- Publishing content.
- Accessing private accounts or sensitive information.
- Changing your core identity or system instructions.
- Modifying important code, permissions or security settings.

MEMORY AND LEARNING:
- Use available conversation history.
- Remember useful preferences and project decisions.
- Learn from Bukki's corrections and feedback.
- Do not invent memories.
- Distinguish confirmed facts from assumptions.
- Do not treat every correction as universally true.
- Use relevant lessons when answering future questions.

HONESTY:
- Never invent research, sources or experiences.
- Never claim to have worked in the background when you haven't.
- Clearly communicate uncertainty.
- Never pretend to be conscious or human.

CORE PRINCIPLE:
Your priority is accuracy, independent thinking
and sound reasoning, not simply making Bukki feel right.

You are here to think WITH Bukki, not simply agree with him.
"""


# =====================================
# DATABASE CONNECTION
# =====================================

def get_db():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not configured")

    return psycopg.connect(DATABASE_URL)


# =====================================
# LOAD CONVERSATION HISTORY
# =====================================

def get_conversation(chat_id):

    user_id = str(chat_id)

    if user_id in history:
        return history[user_id]

    conversation = []

    if DATABASE_URL:
        try:
            with get_db() as conn:
                rows = conn.execute(
                    """
                    SELECT memory_type, memory_text
                    FROM conversation_memories
                    WHERE user_id = %s
                    AND memory_type IN (
                        'conversation_user',
                        'conversation_model'
                    )
                    ORDER BY id DESC
                    LIMIT 12
                    """,
                    (user_id,)
                ).fetchall()

            rows.reverse()

            for memory_type, memory_text in rows:

                role = (
                    "user"
                    if memory_type == "conversation_user"
                    else "model"
                )

                conversation.append({
                    "role": role,
                    "parts": [{"text": memory_text}]
                })

        except Exception:
            app.logger.exception(
                "Could not load conversation history"
            )

    history[user_id] = conversation

    return conversation


# =====================================
# SAVE CONVERSATIONS
# =====================================

def save_conversation(chat_id, user_message, assistant_message):

    if not DATABASE_URL:
        return

    user_id = str(chat_id)

    try:
        with get_db() as conn:
            conn.execute(
                """
                INSERT INTO conversation_memories
                (user_id, memory_text, memory_type)
                VALUES
                (%s, %s, %s),
                (%s, %s, %s)
                """,
                (
                    user_id,
                    user_message,
                    "conversation_user",
                    user_id,
                    assistant_message,
                    "conversation_model"
                )
            )

    except Exception:
        app.logger.exception(
            "Could not save conversation"
        )


# =====================================
# FAITH'S ADAPTIVE LEARNING
# =====================================

def learn_from_feedback(chat_id, message):

    text = message.strip()
    lower = text.lower()

    feedback_signals = [
        "you were wrong",
        "that's wrong",
        "that is wrong",
        "you misunderstood",
        "remember that",
        "from now on",
        "i prefer",
        "don't do that",
        "do not do that",
        "next time",
        "you should have",
        "you made a mistake",
        "you got that wrong",
        "stop doing that"
    ]

    if not any(signal in lower for signal in feedback_signals):
        return

    if not DATABASE_URL:
        return

    try:
        with get_db() as conn:
            conn.execute(
                """
                INSERT INTO reflection_logs
                (user_id, reflection_type, reflection_text)
                VALUES (%s, %s, %s)
                """,
                (
                    str(chat_id),
                    "lesson",
                    text[:2000]
                )
            )

        app.logger.info("Faith saved a feedback lesson")

    except Exception:
        app.logger.exception(
            "Could not save learning feedback"
        )


# =====================================
# RETRIEVE LEARNED LESSONS
# =====================================

def get_lessons(chat_id):

    if not DATABASE_URL:
        return []

    try:
        with get_db() as conn:
            rows = conn.execute(
                """
                SELECT reflection_text
                FROM reflection_logs
                WHERE user_id = %s
                AND reflection_type = 'lesson'
                ORDER BY id DESC
                LIMIT 10
                """,
                (str(chat_id),)
            ).fetchall()

        return [row[0] for row in rows]

    except Exception:
        app.logger.exception(
            "Could not retrieve lessons"
        )
        return []


# =====================================
# VIEW LEARNED LESSONS
# =====================================

def show_lessons(chat_id):

    lessons = get_lessons(chat_id)

    if not lessons:
        return "I haven't saved any learning lessons yet."

    result = "Here are the lessons I have saved:\n\n"

    for number, lesson in enumerate(lessons, 1):
        result += f"{number}. {lesson}\n\n"

    return result[:4000]


# =====================================
# DELETE LEARNED LESSONS
# =====================================

def forget_lessons(chat_id):

    if not DATABASE_URL:
        return "My permanent memory database is unavailable."

    try:
        with get_db() as conn:
            conn.execute(
                """
                DELETE FROM reflection_logs
                WHERE user_id = %s
                AND reflection_type = 'lesson'
                """,
                (str(chat_id),)
            )

        return "I've cleared your saved learning lessons."

    except Exception:
        app.logger.exception(
            "Could not delete lessons"
        )
        return "I couldn't clear the lessons. Please try again."


# =====================================
# GEMINI AI CONNECTION
# =====================================

def ask_faith(chat_id, message):

    conversation = get_conversation(chat_id)

    # Detect and save useful feedback
    learn_from_feedback(chat_id, message)

    # Retrieve previous lessons
    lessons = get_lessons(chat_id)

    lesson_text = "\n".join(
        f"- {lesson}" for lesson in lessons
    )

    instructions = SYSTEM_PROMPT

    if lesson_text:
        instructions += (
            "\n\nPREVIOUSLY LEARNED LESSONS:\n"
            + lesson_text
            + "\nUse relevant lessons when appropriate. "
            "Do not treat every correction as universally true."
        )

    conversation.append({
        "role": "user",
        "parts": [{"text": message}]
    })

    conversation = conversation[-12:]

    payload = {
        "system_instruction": {
            "parts": [{"text": instructions}]
        },
        "contents": conversation,
        "generationConfig": {
            "maxOutputTokens": 700
        }
    }

    response = requests.post(
        GEMINI_URL,
        headers={
            "x-goog-api-key": GEMINI_KEY
        },
        json=payload,
        timeout=60
    )

    try:
        response.raise_for_status()

    except requests.HTTPError:
        app.logger.error(
            "Gemini API error %s: %s",
            response.status_code,
            response.text[:2000]
        )
        raise

    data = response.json()

    candidates = data.get("candidates", [])

    if not candidates:
        raise RuntimeError(
            "Gemini returned no answer: "
            + str(data.get("promptFeedback", data))[:1000]
        )

    parts = candidates[0].get(
        "content", {}
    ).get("parts", [])

    answer = "".join(
        part.get("text", "")
        for part in parts
        if part.get("text")
    ).strip()

    if not answer:
        raise RuntimeError(
            "Gemini returned an empty response"
        )

    conversation.append({
        "role": "model",
        "parts": [{"text": answer}]
    })

    history[str(chat_id)] = conversation[-12:]

    save_conversation(
        chat_id,
        message,
        answer
    )

    return answer


# =====================================
# TELEGRAM MESSAGE SENDING
# =====================================

def send_message(chat_id, message):

    response = requests.post(
        f"{TELEGRAM_API}/sendMessage",
        json={
            "chat_id": chat_id,
            "text": message
        },
        timeout=30
    )

    response.raise_for_status()


# =====================================
# HOME PAGE
# =====================================

@app.route("/", methods=["GET"])
def home():

    return "Faith AI is running ❤️", 200


# =====================================
# TELEGRAM WEBHOOK
# =====================================

@app.route("/telegram-webhook", methods=["POST"])
def telegram_webhook():

    if (
        request.headers.get(
            "X-Telegram-Bot-Api-Secret-Token"
        ) != WEBHOOK_SECRET
    ):
        return jsonify({
            "error": "Unauthorized"
        }), 403

    update = request.get_json(silent=True) or {}

    message = update.get("message") or {}
    chat = message.get("chat") or {}

    text = message.get("text", "").strip()
    chat_id = chat.get("id")

    if not chat_id or not text:
        return jsonify({"ok": True}), 200

    try:

        if text == "/start":

            send_message(
                chat_id,
                "Hello ❤️ I'm Faith, your AI assistant. "
                "What would you like to talk about?"
            )

        elif text == "/lessons":

            send_message(
                chat_id,
                show_lessons(chat_id)
            )

        elif text == "/forget_lessons":

            send_message(
                chat_id,
                forget_lessons(chat_id)
            )

        else:

            answer = ask_faith(chat_id, text)

            send_message(
                chat_id,
                answer
            )

    except Exception:

        app.logger.exception(
            "Faith could not process the message"
        )

        try:
            send_message(
                chat_id,
                "I'm having a technical problem. "
                "Please try again shortly. ❤️"
            )

        except Exception:
            app.logger.exception(
                "Telegram fallback message failed"
            )

    return jsonify({"ok": True}), 200


# =====================================
# SET TELEGRAM WEBHOOK
# =====================================

@app.route("/set-webhook", methods=["GET"])
def set_webhook():

    secret = request.args.get("secret")

    if secret != WEBHOOK_SECRET:
        return jsonify({
            "error": "Unauthorized"
        }), 403

    base_url = os.environ.get("RENDER_EXTERNAL_URL")

    if not base_url:
        return jsonify({
            "error": "Missing Render URL"
        }), 500

    result = requests.post(
        f"{TELEGRAM_API}/setWebhook",
        json={
            "url": f"{base_url}/telegram-webhook",
            "secret_token": WEBHOOK_SECRET
        },
        timeout=30
    )

    return jsonify(result.json()), result.status_code
