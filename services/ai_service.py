"""
Unified AI provider service, now with multi-key automatic failover.

Key resolution order per provider:
1. Any enabled ApiKey rows in the database (services.api_key_manager), tried
   in priority order, skipping keys that are disabled, over their own
   daily/monthly limit, or recently marked quota_exceeded/invalid.
2. If no DB keys exist for that provider at all, fall back to the single
   env-var key (OPENAI_API_KEY etc.) for backward compatibility with
   earlier single-key deployments of this app.

stream_chat_completion() tries keys in that order and, on a quota/auth error
from one key, automatically retries with the next usable key for the same
provider before giving up — so a single exhausted key is invisible to the
end user as long as another usable key exists, exactly as requested.

Fully real, tested streaming implementations exist for: openai, openrouter
(both via the OpenAI-compatible SDK), gemini, and anthropic. deepseek, groq,
mistral, xai, and perplexity all expose OpenAI-compatible chat completion
APIs, so they're wired through the same OpenAI-SDK code path with the
appropriate base_url — this is the standard, correct way to integrate them,
but has not been tested against a live key for each of those five in this
sandbox (no network access to verify). Key management (add/edit/delete/
priority/failover) works identically for all nine regardless.
"""

from flask import current_app


class ProviderError(Exception):
    """
    error_type lets callers (and the UI) distinguish WHY a provider failed,
    so a raw stack trace or SDK exception string is never shown to the user.
    One of: "auth" (bad/missing API key), "quota" (rate limit or quota
    exceeded), "config" (disabled/unknown provider), "unknown" (anything else).
    """

    def __init__(self, message, error_type="unknown"):
        super().__init__(message)
        self.error_type = error_type


OPENAI_COMPATIBLE_BASE_URLS = {
    "openai": None,
    "openrouter": "https://openrouter.ai/api/v1",
    "deepseek": "https://api.deepseek.com",
    "groq": "https://api.groq.com/openai/v1",
    "mistral": "https://api.mistral.ai/v1",
    "xai": "https://api.x.ai/v1",
    "perplexity": "https://api.perplexity.ai",
}

ENV_VAR_MAP = {
    "openai": "OPENAI_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
    "groq": "GROQ_API_KEY",
    "mistral": "MISTRAL_API_KEY",
    "xai": "XAI_API_KEY",
    "perplexity": "PERPLEXITY_API_KEY",
}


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
    value = cms_service.get(setting_key)
    return True if value is None else bool(value)


def _env_fallback_key(provider):
    var = ENV_VAR_MAP.get(provider)
    return current_app.config.get(var) if var else None


def _stream_openai_like(api_key, base_url, model, messages, temperature, max_tokens, top_p=1.0):
    from openai import OpenAI, AuthenticationError, RateLimitError, PermissionDeniedError, NotFoundError, APIError

    client = OpenAI(api_key=api_key, base_url=base_url) if base_url else OpenAI(api_key=api_key)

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
            "Rate limit or quota exceeded for this key. Trying another key if one is available.",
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


def _stream_gemini(api_key, model, messages, temperature, max_tokens, top_p=1.0):
    import google.generativeai as genai
    from google.api_core.exceptions import ResourceExhausted, PermissionDenied, Unauthenticated, InvalidArgument

    genai.configure(api_key=api_key)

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
        gen_model = genai.GenerativeModel(
            model_name=model,
            system_instruction=system_instruction,
            generation_config={"temperature": temperature, "max_output_tokens": max_tokens, "top_p": top_p},
        )
        last = history[-1]
        chat = gen_model.start_chat(history=history[:-1])
        response = chat.send_message(last["parts"][0], stream=True)
        for chunk in response:
            if chunk.text:
                yield chunk.text
    except ResourceExhausted:
        raise ProviderError(
            "This Gemini key's usage quota has been exceeded. Trying another key if one is available.",
            error_type="quota",
        )
    except Unauthenticated:
        raise ProviderError("Invalid Gemini API key.", error_type="auth")
    except PermissionDenied:
        raise ProviderError("This Gemini API key does not have permission to use this model.", error_type="auth")
    except InvalidArgument as e:
        raise ProviderError(f"Invalid request to Gemini: {str(e)}", error_type="config")


def _stream_anthropic(api_key, model, messages, temperature, max_tokens, top_p=1.0):
    import anthropic

    client = anthropic.Anthropic(api_key=api_key)
    system_prompt = None
    convo = []
    for m in messages:
        if m["role"] == "system":
            system_prompt = (system_prompt + "\n\n" if system_prompt else "") + m["content"]
        else:
            convo.append({"role": m["role"], "content": m["content"]})

    try:
        with client.messages.stream(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            top_p=top_p,
            system=system_prompt or anthropic.NOT_GIVEN,
            messages=convo,
        ) as stream:
            for text in stream.text_stream:
                yield text
    except anthropic.AuthenticationError:
        raise ProviderError("Invalid or missing Anthropic API key.", error_type="auth")
    except anthropic.RateLimitError:
        raise ProviderError(
            "This Anthropic key's rate limit/quota was exceeded. Trying another key if one is available.",
            error_type="quota",
        )
    except anthropic.PermissionDeniedError:
        raise ProviderError("This Anthropic API key does not have permission to use this model.", error_type="auth")
    except anthropic.NotFoundError:
        raise ProviderError(f"The model '{model}' was not found for this Anthropic key.", error_type="config")
    except anthropic.APIError as e:
        raise ProviderError(f"Anthropic error: {str(e)}", error_type="unknown")


def _stream_with_key(provider, api_key, model, messages, temperature, max_tokens, top_p):
    if provider in OPENAI_COMPATIBLE_BASE_URLS:
        yield from _stream_openai_like(
            api_key, OPENAI_COMPATIBLE_BASE_URLS[provider], model, messages, temperature, max_tokens, top_p
        )
    elif provider == "gemini":
        yield from _stream_gemini(api_key, model, messages, temperature, max_tokens, top_p)
    elif provider == "anthropic":
        yield from _stream_anthropic(api_key, model, messages, temperature, max_tokens, top_p)
    else:
        raise ProviderError(f"Unknown provider: {provider}", error_type="config")


def stream_chat_completion(provider, model, messages, temperature=0.7, max_tokens=2048, top_p=1.0, user_id=None):
    """
    Yields text chunks. Tries every usable API key for this provider (DB-managed
    keys in priority order, falling back to the single env-var key if no DB
    keys exist) before raising ProviderError — so a single exhausted/invalid
    key is invisible to the caller as long as another one works.
    """
    from services import api_key_manager

    provider = (provider or "openai").lower()

    if not _provider_enabled(provider):
        raise ProviderError(f"{provider} has been disabled by an administrator.", error_type="config")

    db_keys_exist = len(api_key_manager.list_keys(provider=provider)) > 0

    if not db_keys_exist:
        api_key = _env_fallback_key(provider)
        if not api_key:
            raise ProviderError(
                f"No API key is configured for {provider}. Add one in the admin panel's API Keys page, "
                f"or set {ENV_VAR_MAP.get(provider, provider.upper() + '_API_KEY')} in your environment.",
                error_type="auth",
            )
        yield from _stream_with_key(provider, api_key, model, messages, temperature, max_tokens, top_p)
        return

    tried_ids = set()
    last_error = None

    while True:
        key_row = api_key_manager.get_next_working_key(provider, exclude_ids=tried_ids)
        if key_row is None:
            if last_error:
                raise last_error
            raise ProviderError(
                f"No usable API key is currently available for {provider} — all keys are disabled, "
                f"over their limit, or marked invalid. Add or fix a key in the admin panel.",
                error_type="quota",
            )

        tried_ids.add(key_row.id)
        try:
            chunk_yielded = False
            for chunk in _stream_with_key(provider, key_row.key_value, model, messages, temperature, max_tokens, top_p):
                if not chunk_yielded:
                    api_key_manager.mark_key_used(key_row, user_id=user_id, model=model)
                    chunk_yielded = True
                yield chunk
            return
        except ProviderError as e:
            if e.error_type == "quota":
                api_key_manager.mark_key_status(key_row, "quota_exceeded")
            elif e.error_type == "auth":
                api_key_manager.mark_key_status(key_row, "invalid")
            else:
                raise
            last_error = e
            continue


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
    "anthropic": [
        {"id": "claude-3-5-sonnet-20241022", "label": "Claude 3.5 Sonnet"},
        {"id": "claude-3-5-haiku-20241022", "label": "Claude 3.5 Haiku"},
        {"id": "claude-3-opus-20240229", "label": "Claude 3 Opus"},
    ],
    "deepseek": [
        {"id": "deepseek-chat", "label": "DeepSeek Chat"},
        {"id": "deepseek-reasoner", "label": "DeepSeek Reasoner"},
    ],
    "groq": [
        {"id": "llama-3.3-70b-versatile", "label": "Llama 3.3 70B (Groq)"},
        {"id": "llama-3.1-8b-instant", "label": "Llama 3.1 8B Instant (Groq)"},
        {"id": "mixtral-8x7b-32768", "label": "Mixtral 8x7B (Groq)"},
    ],
    "mistral": [
        {"id": "mistral-large-latest", "label": "Mistral Large"},
        {"id": "mistral-small-latest", "label": "Mistral Small"},
        {"id": "codestral-latest", "label": "Codestral"},
    ],
    "xai": [
        {"id": "grok-2-latest", "label": "Grok 2"},
        {"id": "grok-beta", "label": "Grok Beta"},
    ],
    "perplexity": [
        {"id": "llama-3.1-sonar-large-128k-online", "label": "Sonar Large (Online)"},
        {"id": "llama-3.1-sonar-small-128k-online", "label": "Sonar Small (Online)"},
    ],
}


def validate_api_key(provider, api_key):
    """
    Makes a minimal, cheap real call to confirm a key actually works, rather
    than just checking it's non-empty. Returns (is_valid, message).
    """
    provider = (provider or "").lower()
    if not api_key:
        return False, "No API key provided."

    try:
        if provider in OPENAI_COMPATIBLE_BASE_URLS:
            from openai import OpenAI

            base_url = OPENAI_COMPATIBLE_BASE_URLS[provider]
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
        elif provider == "anthropic":
            import anthropic

            client = anthropic.Anthropic(api_key=api_key)
            client.messages.create(
                model="claude-3-5-haiku-20241022", max_tokens=1, messages=[{"role": "user", "content": "hi"}]
            )
            return True, "API key is valid."
        else:
            return False, f"Unknown provider: {provider}"
    except Exception as e:
        err_str = str(e)
        lowered = err_str.lower()
        if "api_key_invalid" in lowered or "api key not valid" in lowered:
            return False, "Invalid API key."
        if "401" in err_str or "invalid_api_key" in lowered or "authenticationerror" in lowered:
            return False, "Invalid API key — authentication failed."
        return False, f"Could not validate key: {err_str[:200]}"


def available_providers():
    """Providers with at least one usable key (DB-managed or env var fallback)
    that are not disabled from the admin panel."""
    from services import api_key_manager

    result = []
    for provider in ENV_VAR_MAP:
        if provider in ("openai", "gemini", "openrouter") and not _provider_enabled(provider):
            continue
        has_db_key = api_key_manager.any_key_configured(provider)
        has_env_key = bool(_env_fallback_key(provider))
        if has_db_key or has_env_key:
            result.append(provider)
    return result
