"""
Unified AI provider service.

Supports OpenAI, Google Gemini, and OpenRouter through a single streaming
interface: stream_chat_completion(provider, model, messages, temperature, max_tokens)
which yields plain text chunks as they arrive.

All providers are called lazily (clients constructed per-request) so a
missing API key for an unused provider never breaks app startup.

Provider enable/disable and the streaming toggle are admin-configurable via
the CMS (services/cms_service) — a provider with a valid API key can still be
turned off from the admin panel without touching environment variables.
"""

from flask import current_app


class ProviderError(Exception):
    """
    error_type lets callers (and the UI) distinguish WHY a provider failed,
    so a raw stack trace or SDK exception string is never shown to the user —
    see error_type usages in routes/api_messages.py for the user-facing copy.
    One of: "auth" (bad/missing API key), "quota" (rate limit or quota
    exceeded), "config" (disabled/unknown provider), "unknown" (anything else).
    """

    def __init__(self, message, error_type="unknown"):
        super().__init__(message)
        self.error_type = error_type


def _provider_enabled(provider):
    from services import cms_service

    key_map = {
        "openai": "ai_openai_enabled",
        "gemini": "ai_gemini_enabled",
        "openrouter": "ai_openrouter_enabled",
    }
    setting_key = key_map.get(provider)
    if not setting_key:
        return True
    # Default to enabled if the setting hasn't been created yet (e.g. very
    # first request before the DB seed has run in some edge case).
    value = cms_service.get(setting_key)
    return True if value is None else bool(value)


def _openai_client():
    from openai import OpenAI

    api_key = current_app.config.get("OPENAI_API_KEY")
    if not api_key:
        raise ProviderError(
            "OpenAI API key is not configured. Set OPENAI_API_KEY in your .env file.", error_type="auth"
        )
    return OpenAI(api_key=api_key)


def _openrouter_client():
    from openai import OpenAI

    api_key = current_app.config.get("OPENROUTER_API_KEY")
    if not api_key:
        raise ProviderError(
            "OpenRouter API key is not configured. Set OPENROUTER_API_KEY in your .env file.", error_type="auth"
        )
    return OpenAI(api_key=api_key, base_url="https://openrouter.ai/api/v1")


def _gemini_client():
    import google.generativeai as genai

    api_key = current_app.config.get("GEMINI_API_KEY")
    if not api_key:
        raise ProviderError(
            "Gemini API key is not configured. Set GEMINI_API_KEY in your .env file.", error_type="auth"
        )
    genai.configure(api_key=api_key)
    return genai


def _stream_openai_like(client, model, messages, temperature, max_tokens, top_p=1.0):
    from openai import AuthenticationError, RateLimitError, PermissionDeniedError, NotFoundError, APIError

    try:
        stream = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            top_p=top_p,
            stream=True,
        )
        for chunk in stream:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            content = getattr(delta, "content", None)
            if content:
                yield content
    except AuthenticationError:
        raise ProviderError("Invalid or missing API key. Please check your API key configuration.", error_type="auth")
    except RateLimitError:
        raise ProviderError(
            "Rate limit or quota exceeded for this provider. Please try again shortly, or switch providers.",
            error_type="quota",
        )
    except NotFoundError:
        raise ProviderError(
            f"The model '{model}' was not found or is not available for this API key.", error_type="config"
        )
    except PermissionDeniedError:
        raise ProviderError("This API key does not have permission to use this model.", error_type="auth")
    except APIError as e:
        raise ProviderError(f"Provider error: {str(e)}", error_type="unknown")


def _stream_gemini(genai_module, model, messages, temperature, max_tokens, top_p=1.0):
    from google.api_core.exceptions import ResourceExhausted, PermissionDenied, Unauthenticated, InvalidArgument

    # Gemini uses a different message format: split system prompt, map roles.
    system_instruction = None
    history = []
    for m in messages:
        if m["role"] == "system":
            system_instruction = m["content"]
        elif m["role"] == "user":
            history.append({"role": "user", "parts": [m["content"]]})
        elif m["role"] == "assistant":
            history.append({"role": "model", "parts": [m["content"]]})

    if not history:
        return

    try:
        gen_model = genai_module.GenerativeModel(
            model_name=model,
            system_instruction=system_instruction,
            generation_config={
                "temperature": temperature,
                "max_output_tokens": max_tokens,
                "top_p": top_p,
            },
        )

        last = history[-1]
        convo_history = history[:-1]
        chat = gen_model.start_chat(history=convo_history)
        response = chat.send_message(last["parts"][0], stream=True)
        for chunk in response:
            if chunk.text:
                yield chunk.text
    except ResourceExhausted:
        raise ProviderError(
            "Gemini's usage quota has been exceeded for this API key. Please try again later, check your "
            "Google AI Studio quota, or switch to a different provider.",
            error_type="quota",
        )
    except Unauthenticated:
        raise ProviderError("Invalid Gemini API key. Please check your API key configuration.", error_type="auth")
    except PermissionDenied:
        raise ProviderError(
            "This Gemini API key does not have permission to use this model.", error_type="auth"
        )
    except InvalidArgument as e:
        raise ProviderError(f"Invalid request to Gemini: {str(e)}", error_type="config")


def stream_chat_completion(provider, model, messages, temperature=0.7, max_tokens=2048, top_p=1.0):
    """
    Yields text chunks. Raises ProviderError on configuration/API problems,
    or if the provider has been disabled from the admin panel even though its
    API key is configured (caught by the caller and surfaced to the client).
    """
    provider = (provider or "openai").lower()

    if not _provider_enabled(provider):
        raise ProviderError(f"{provider} has been disabled by an administrator.", error_type="config")

    try:
        if provider == "openai":
            client = _openai_client()
            yield from _stream_openai_like(client, model, messages, temperature, max_tokens, top_p)
        elif provider == "openrouter":
            client = _openrouter_client()
            yield from _stream_openai_like(client, model, messages, temperature, max_tokens, top_p)
        elif provider == "gemini":
            genai_module = _gemini_client()
            yield from _stream_gemini(genai_module, model, messages, temperature, max_tokens, top_p)
        else:
            raise ProviderError(f"Unknown provider: {provider}", error_type="config")
    except ProviderError:
        raise
    except Exception as e:
        # Normalize any SDK-specific exception we didn't explicitly classify above.
        raise ProviderError(f"{provider} error: {str(e)}", error_type="unknown")


PROVIDER_MODELS = {
    "openai": [
        {"id": "gpt-4.1", "label": "GPT-4.1"},
        {"id": "gpt-4o", "label": "GPT-4o"},
        {"id": "gpt-4o-mini", "label": "GPT-4o Mini"},
        {"id": "gpt-4-turbo", "label": "GPT-4 Turbo"},
        {"id": "o3-mini", "label": "o3-mini"},
    ],
    "gemini": [
        {"id": "gemini-2.0-flash", "label": "Gemini 2.0 Flash"},
        {"id": "gemini-1.5-pro", "label": "Gemini 1.5 Pro"},
        {"id": "gemini-1.5-flash", "label": "Gemini 1.5 Flash"},
    ],
    "openrouter": [
        {"id": "openai/gpt-4.1", "label": "OpenRouter: GPT-4.1"},
        {"id": "openai/gpt-4o-mini", "label": "OpenRouter: GPT-4o Mini"},
        {"id": "anthropic/claude-3.5-sonnet", "label": "OpenRouter: Claude 3.5 Sonnet"},
        {"id": "meta-llama/llama-3.1-70b-instruct", "label": "OpenRouter: Llama 3.1 70B"},
        {"id": "google/gemini-flash-1.5", "label": "OpenRouter: Gemini Flash 1.5"},
    ],
}


def validate_api_key(provider, api_key):
    """
    Makes a minimal, cheap real call to confirm a key actually works, rather
    than just checking it's non-empty. Returns (is_valid, message). Used by
    the admin panel's AI Settings page so a bad key is caught immediately
    instead of surfacing only when a user tries to chat.
    """
    provider = (provider or "").lower()
    if not api_key:
        return False, "No API key provided."

    try:
        if provider == "openai" or provider == "openrouter":
            from openai import OpenAI, AuthenticationError

            base_url = "https://openrouter.ai/api/v1" if provider == "openrouter" else None
            client = OpenAI(api_key=api_key, base_url=base_url) if base_url else OpenAI(api_key=api_key)
            client.models.list()
            return True, "API key is valid."
        elif provider == "gemini":
            import google.generativeai as genai

            genai.configure(api_key=api_key)
            models = list(genai.list_models())
            if not models:
                return False, "Key accepted but no models were returned — check your Google AI Studio project."
            return True, "API key is valid."
        else:
            return False, f"Unknown provider: {provider}"
    except Exception as e:
        from openai import AuthenticationError as OpenAIAuthError

        err_str = str(e)
        if "API_KEY_INVALID" in err_str or "API key not valid" in err_str:
            return False, "Invalid Gemini API key."
        if isinstance(e, OpenAIAuthError) or "401" in err_str or "invalid_api_key" in err_str.lower():
            return False, "Invalid API key — authentication failed."
        return False, f"Could not validate key: {err_str[:200]}"


def available_providers():
    """Return providers that have an API key configured AND are not disabled
    from the admin panel."""
    result = []
    if current_app.config.get("OPENAI_API_KEY") and _provider_enabled("openai"):
        result.append("openai")
    if current_app.config.get("GEMINI_API_KEY") and _provider_enabled("gemini"):
        result.append("gemini")
    if current_app.config.get("OPENROUTER_API_KEY") and _provider_enabled("openrouter"):
        result.append("openrouter")
    return result
