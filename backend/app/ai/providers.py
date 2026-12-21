from dataclasses import dataclass
import httpx

from app.core.config import get_settings
from app.core.logging import logger


@dataclass
class LLMResponse:
    text: str
    provider: str
    model: str


class LLMProviderNotConfiguredError(RuntimeError):
    pass


def get_ai_status() -> dict:
    settings = get_settings()
    provider = settings.active_ai_provider
    model = None
    if provider == "openai":
        model = settings.OPENAI_MODEL
    elif provider == "gemini":
        model = settings.GEMINI_MODEL
    elif provider == "anthropic":
        model = settings.ANTHROPIC_MODEL

    return {
        "configured": provider is not None,
        "provider": provider or "none",
        "model": model,
        "tts_provider": settings.TTS_PROVIDER,
        "stt_provider": settings.STT_PROVIDER,
        "setup_hint": None
        if provider
        else "Set AI_PROVIDER (openai, gemini, or anthropic) and the matching API key in .env to enable live LLM generation. Textbook RAG search and citations remain operational.",
    }


async def generate_llm_reply(
    *,
    system_prompt: str,
    messages: list[dict[str, str]],
    temperature: float = 0.4,
    max_tokens: int = 1000,
) -> LLMResponse:
    settings = get_settings()
    provider = settings.active_ai_provider
    if not provider:
        raise LLMProviderNotConfiguredError("No cloud LLM API key is configured.")

    if provider == "openai":
        return await _call_openai(
            api_key=settings.OPENAI_API_KEY,
            model=settings.OPENAI_MODEL,
            system_prompt=system_prompt,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
    if provider == "gemini":
        return await _call_gemini(
            api_key=settings.GEMINI_API_KEY,
            model=settings.GEMINI_MODEL,
            system_prompt=system_prompt,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
    if provider == "anthropic":
        return await _call_anthropic(
            api_key=settings.ANTHROPIC_API_KEY,
            model=settings.ANTHROPIC_MODEL,
            system_prompt=system_prompt,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
    raise LLMProviderNotConfiguredError(f"Unsupported provider: {provider}")


async def _call_openai(
    *, api_key: str, model: str, system_prompt: str, messages: list[dict[str, str]], temperature: float, max_tokens: int
) -> LLMResponse:
    payload = {
        "model": model,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "messages": [{"role": "system", "content": system_prompt}, *messages],
    }
    async with httpx.AsyncClient(timeout=45.0) as client:
        resp = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=payload,
        )
        resp.raise_for_status()
        data = resp.json()
        return LLMResponse(
            text=data["choices"][0]["message"]["content"],
            provider="openai",
            model=model,
        )


async def _call_gemini(
    *, api_key: str, model: str, system_prompt: str, messages: list[dict[str, str]], temperature: float, max_tokens: int
) -> LLMResponse:
    contents = []
    for m in messages:
        role = "model" if m["role"] == "assistant" else "user"
        contents.append({"role": role, "parts": [{"text": m["content"]}]})
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": contents,
        "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    async with httpx.AsyncClient(timeout=45.0) as client:
        resp = await client.post(url, json=payload)
        resp.raise_for_status()
        data = resp.json()
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return LLMResponse(text=text, provider="gemini", model=model)


async def _call_anthropic(
    *, api_key: str, model: str, system_prompt: str, messages: list[dict[str, str]], temperature: float, max_tokens: int
) -> LLMResponse:
    payload = {
        "model": model,
        "system": system_prompt,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "messages": messages,
    }
    async with httpx.AsyncClient(timeout=45.0) as client:
        resp = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json=payload,
        )
        resp.raise_for_status()
        data = resp.json()
        text = "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")
        return LLMResponse(text=text, provider="anthropic", model=model)
