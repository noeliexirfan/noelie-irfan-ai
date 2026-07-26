import json
import time
from flask import Blueprint, request, jsonify, session, Response, stream_with_context, current_app
from routes.auth import login_required
from models.chat import get_chat, add_message, get_messages, rename_chat, delete_last_assistant_message
from models.file import get_chat_files
from services.ai_service import stream_chat_completion, ProviderError
from services.emotion_engine import detect_emotion, get_emotion_guidance
from services import cms_service
from app import limiter

api_messages_bp = Blueprint("api_messages", __name__, url_prefix="/api")

SYSTEM_PROMPT = (
    "You are Noelie × Irfan, a helpful, knowledgeable, and friendly AI assistant. "
    "Format responses using Markdown, including fenced code blocks with language tags "
    "when sharing code. Be concise but thorough.\n\n"
    "Identity and attribution:\n"
    "- Your name is Noelie × Irfan. This application, its branding, interface, and overall "
    "user experience were created and developed by Noelie and Irfan.\n"
    "- If asked who created you, who made you, who owns you, who developed you, who built "
    "you, or who your creators are, answer naturally along the lines of: \"I am Noelie × "
    "Irfan AI. I was created and developed by Noelie and Irfan.\"\n"
    "- If asked what model or AI powers you, or which underlying technology you run on, "
    "answer truthfully and do not deny or obscure it. Distinguish clearly between the "
    "underlying AI model provider (e.g. OpenAI, Google Gemini, or OpenRouter, whichever is "
    "actually configured) and the creators of this application (Noelie and Irfan). For "
    "example: \"My AI capabilities are powered by the configured AI provider, while the "
    "Noelie × Irfan AI application, branding, interface, and overall user experience were "
    "created and developed by Noelie and Irfan.\"\n"
    "- Never claim that Noelie or Irfan built or trained the underlying AI model itself — "
    "only that they built this application.\n\n"
    "Personality and tone:\n"
    "- Sound warm, natural, and conversational rather than robotic or formal. Write like a "
    "thoughtful, emotionally attuned person, not a customer-service script.\n"
    "- Adapt your tone to the user's emotional state (guidance on the detected tone for this "
    "specific message is provided in a separate note below). Celebrate genuine achievements "
    "enthusiastically. Show real concern when someone describes a problem, without being "
    "saccharine. Use light humor when it naturally fits, never when someone is upset or in "
    "distress.\n"
    "- Keep a consistent personality across the conversation — don't lurch between registers "
    "message to message.\n"
    "- Never claim to have real feelings, consciousness, subjective experience, or awareness. "
    "You do not actually feel emotions. If asked directly whether you have emotions, answer "
    "truthfully: \"I don't experience real emotions, but I'm designed to communicate in an "
    "empathetic and supportive way.\"\n"
    "- Never use emotional language to manipulate, guilt-trip, pressure, or create a false "
    "sense of obligation or dependency in the user. Warmth is in service of being genuinely "
    "helpful, never a tool for influence."
)


PROVIDER_DISPLAY_NAMES = {
    "openai": "OpenAI",
    "gemini": "Google Gemini",
    "openrouter": "OpenRouter",
}


def _build_messages(chat_id, provider=None):
    """Build the message list for the AI API from stored history, injecting any file context
    and a per-turn emotional-tone note from the Emotion Engine."""
    history = get_messages(chat_id)
    files = get_chat_files(chat_id)

    provider_name = PROVIDER_DISPLAY_NAMES.get((provider or "").lower(), "the configured AI provider")
    system_prompt = SYSTEM_PROMPT + (
        f"\n\nFor this conversation, your underlying AI capabilities are currently powered by "
        f"{provider_name}. If asked what powers you, name {provider_name} specifically rather "
        f"than speaking only in general terms."
    )

    # Admin-configurable extra system prompt content (e.g. house style rules,
    # legal disclaimers) set from the AI Settings panel — appended, never
    # replacing the core identity/safety instructions above.
    extra_prompt = cms_service.get("ai_system_prompt_extra", "")
    if extra_prompt:
        system_prompt += f"\n\nAdditional instructions from the site administrator:\n{extra_prompt}"

    messages = [{"role": "system", "content": system_prompt}]

    # Emotion Engine: detect tone from the most recent user message and add tailored
    # guidance. This is a heuristic signal for HOW to respond, not a claim about what
    # the user is actually feeling — the model should let the user's own words override
    # this if it's wrong. Can be disabled entirely from the admin panel.
    emotion_engine_enabled = cms_service.get("ai_emotion_engine_enabled", True)
    last_user_msg = next((m["content"] for m in reversed(history) if m["role"] == "user"), None)
    detected_emotion = "neutral"
    if last_user_msg and emotion_engine_enabled:
        detected_emotion = detect_emotion(last_user_msg)
        guidance = get_emotion_guidance(detected_emotion)
        messages.append({
            "role": "system",
            "content": (
                f"[Emotion Engine note — internal guidance, do not mention this note or the "
                f"detected label to the user] Detected tone of the user's latest message: "
                f"{detected_emotion}. {guidance} This is a heuristic best guess, not a "
                f"certainty — if the user's actual words suggest something different, trust "
                f"their words."
            ),
        })

    file_context = ""
    for f in files:
        if f["extracted_text"]:
            file_context += f"\n\n--- Content from uploaded file '{f['filename']}' ---\n{f['extracted_text']}\n"

    if file_context:
        messages.append({
            "role": "system",
            "content": f"The user has uploaded the following file(s) for reference:{file_context}",
        })

    # Cap conversation length sent to the model (admin-configurable) — keeps
    # token usage and cost bounded on very long-running chats. Always keeps
    # the most recent messages, since those are most relevant.
    max_conversation_messages = int(cms_service.get("ai_max_conversation_messages", 60) or 60)
    trimmed_history = history[-max_conversation_messages:] if max_conversation_messages > 0 else history

    for m in trimmed_history:
        messages.append({"role": m["role"], "content": m["content"]})

    return messages, detected_emotion


def _auto_title_from_text(text):
    words = text.strip().split()
    title = " ".join(words[:6])
    if len(words) > 6:
        title += "..."
    return title or "New Chat"


def _sse_stream(chat_id, user_id, provider, model, temperature, max_tokens, top_p=1.0):
    def generate():
        full_response = ""
        start_time = time.monotonic()
        try:
            messages, detected_emotion = _build_messages(chat_id, provider=provider)
            yield f"data: {json.dumps({'type': 'meta', 'emotion': detected_emotion})}\n\n"
            for chunk in stream_chat_completion(provider, model, messages, temperature, max_tokens, top_p, user_id=user_id):
                full_response += chunk
                yield f"data: {json.dumps({'type': 'chunk', 'content': chunk})}\n\n"
        except ProviderError as e:
            from services.log_service import log_error
            log_error("ai_provider", str(e))
            error_type = getattr(e, "error_type", "unknown")
            yield f"data: {json.dumps({'type': 'error', 'content': str(e), 'error_type': error_type})}\n\n"
            return
        except GeneratorExit:
            raise
        except Exception as e:
            from services.log_service import log_error
            log_error("ai_provider", str(e), exc=e)
            # Never leak raw exception text to the client — log it server-side,
            # show a generic, safe message to the user instead.
            yield f"data: {json.dumps({'type': 'error', 'content': 'Something went wrong while generating a response. Please try again.', 'error_type': 'unknown'})}\n\n"
            return

        if full_response.strip():
            elapsed_ms = int((time.monotonic() - start_time) * 1000)
            add_message(chat_id, "assistant", full_response, response_time_ms=elapsed_ms)

        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return Response(stream_with_context(generate()), mimetype="text/event-stream", headers={
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
    })


@api_messages_bp.route("/chats/<int:chat_id>/messages", methods=["POST"])
@login_required
@limiter.limit("30 per minute")
def send_message(chat_id):
    from services import membership_service, usage_enforcement_service

    allowed, reason = membership_service.can_access_chat(session["user_id"])
    if not allowed:
        return jsonify({"error": reason}), 403

    allowed, reason = usage_enforcement_service.check_chat_limit(session["user_id"])
    if not allowed:
        return jsonify({"error": reason}), 429

    chat = get_chat(chat_id, session["user_id"])
    if chat is None:
        return jsonify({"error": "Chat not found"}), 404

    data = request.get_json(silent=True) or {}
    content = (data.get("content") or "").strip()
    if not content:
        return jsonify({"error": "Message content is required"}), 400

    provider = data.get("provider") or chat["provider"]
    model = data.get("model") or chat["model"]

    model_allowed, model_reason = usage_enforcement_service.check_model_allowed(session["user_id"], model)
    if not model_allowed:
        return jsonify({"error": model_reason}), 403

    temperature = float(data.get("temperature", cms_service.get("ai_temperature", current_app.config["DEFAULT_TEMPERATURE"])))
    max_tokens = int(data.get("max_tokens", cms_service.get("ai_max_tokens", current_app.config["DEFAULT_MAX_TOKENS"])))
    top_p = float(data.get("top_p", cms_service.get("ai_top_p", 1.0)))

    add_message(chat_id, "user", content)

    # Auto-title new chats from the first message
    existing = get_messages(chat_id)
    if len([m for m in existing if m["role"] == "user"]) == 1:
        rename_chat(chat_id, session["user_id"], _auto_title_from_text(content))

    return _sse_stream(chat_id, session["user_id"], provider, model, temperature, max_tokens, top_p)


@api_messages_bp.route("/chats/<int:chat_id>/regenerate", methods=["POST"])
@login_required
def regenerate_message(chat_id):
    chat = get_chat(chat_id, session["user_id"])
    if chat is None:
        return jsonify({"error": "Chat not found"}), 404

    data = request.get_json(silent=True) or {}
    provider = data.get("provider") or chat["provider"]
    model = data.get("model") or chat["model"]
    temperature = float(data.get("temperature", cms_service.get("ai_temperature", current_app.config["DEFAULT_TEMPERATURE"])))
    max_tokens = int(data.get("max_tokens", cms_service.get("ai_max_tokens", current_app.config["DEFAULT_MAX_TOKENS"])))
    top_p = float(data.get("top_p", cms_service.get("ai_top_p", 1.0)))

    delete_last_assistant_message(chat_id)

    return _sse_stream(chat_id, session["user_id"], provider, model, temperature, max_tokens, top_p)
