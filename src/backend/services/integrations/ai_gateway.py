import json
import logging
import time
from collections.abc import Iterator
from dataclasses import dataclass

import anthropic
import httpx

from backend.database.connection import SessionLocal
from backend.services.settings.settings_store import (
    AI_API_KEY_KEY,
    AI_BASE_URL_KEY,
    AI_MODEL_KEY,
    AI_PROVIDER_KEY,
    DEFAULT_AI_BASE_URL,
    DEFAULT_AI_MODEL,
    DEFAULT_AI_PROVIDER,
    get_setting,
)

logger = logging.getLogger(__name__)

# The one place that talks to the language model. Tutor lessons, self-tests and any future feature call this,
# so the provider, model and key are set in one spot. Nothing here knows about students or sessions.
# The provider, key, address and model come from the admin panel. A missing key means offline mode.
@dataclass(frozen=True)
class AIResult:
    text: str
    input_tokens: int
    output_tokens: int
    mode: str  # "live" when the model answered, "offline" when no key or model is configured
    stop_reason: str | None = None  # why the model stopped, for example "max_tokens" when the reply was cut off


@dataclass(frozen=True)
class AIConfig:
    provider: str  # "anthropic" or "openai" (any OpenAI-compatible service)
    api_key: str | None
    base_url: str
    model: str

    @property
    def ready(self) -> bool:
        return bool(self.api_key and self.model)


def current_config() -> AIConfig:
    with SessionLocal() as db:
        provider = (get_setting(db, AI_PROVIDER_KEY, DEFAULT_AI_PROVIDER) or DEFAULT_AI_PROVIDER).strip().lower()
        if provider == "openai":
            api_key = get_setting(db, AI_API_KEY_KEY)
            model = get_setting(db, AI_MODEL_KEY)
            base_url = get_setting(db, AI_BASE_URL_KEY, DEFAULT_AI_BASE_URL)
        else:
            provider = "anthropic"
            api_key = get_setting(db, AI_API_KEY_KEY)
            model = get_setting(db, AI_MODEL_KEY, DEFAULT_AI_MODEL)
            base_url = get_setting(db, AI_BASE_URL_KEY, DEFAULT_AI_BASE_URL)
    return AIConfig(provider=provider, api_key=api_key or None, base_url=base_url.rstrip("/"), model=model)


def complete(system_prompt: str, messages: list[dict], max_tokens: int = 300) -> AIResult:
    # The Messages API expects the conversation to start with a user turn.
    if not messages or messages[0]["role"] != "user":
        messages = [{"role": "user", "content": "Hi, I am ready to start."}] + messages

    config = current_config()
    started = time.perf_counter()
    if not config.ready:
        result = _offline(messages)
    elif config.provider == "openai":
        result = _openai_complete(config, system_prompt, messages, max_tokens)
    else:
        client = anthropic.Anthropic(api_key=config.api_key)
        response = client.messages.create(
            model=config.model,
            max_tokens=max_tokens,
            system=system_prompt,
            messages=messages,
        )
        text = "".join(block.text for block in response.content if block.type == "text").strip()
        result = AIResult(
            text=text,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            mode="live",
            stop_reason=response.stop_reason,
        )
    # One line per call, so a slow reply can be traced to the model, the prompt or the network.
    logger.info(
        "AI complete provider=%s model=%s prompt_chars=%d max_tokens=%d duration_ms=%d input_tokens=%d output_tokens=%d stop=%s mode=%s",
        config.provider, config.model, len(system_prompt), max_tokens,
        int((time.perf_counter() - started) * 1000), result.input_tokens, result.output_tokens,
        result.stop_reason, result.mode,
    )
    return result


def stream_complete(system_prompt: str, messages: list[dict], usage: dict, max_tokens: int = 300) -> Iterator[str]:
    # Same model and key as complete(), but the text is sent in pieces as it is written.
    # The token counts are put in usage once the reply has ended.
    if not messages or messages[0]["role"] != "user":
        messages = [{"role": "user", "content": "Hi, I am ready to start."}] + messages

    config = current_config()
    started = time.perf_counter()
    first_piece_at: float | None = None
    if not config.ready:
        result = _offline(messages)
        usage.update(input_tokens=result.input_tokens, output_tokens=result.output_tokens)
        for word in result.text.split(" "):
            if first_piece_at is None:
                first_piece_at = time.perf_counter()
            yield word + " "
    elif config.provider == "openai":
        for piece in _openai_stream(config, system_prompt, messages, usage, max_tokens):
            if first_piece_at is None:
                first_piece_at = time.perf_counter()
            yield piece
    else:
        client = anthropic.Anthropic(api_key=config.api_key)
        with client.messages.stream(
            model=config.model,
            max_tokens=max_tokens,
            system=system_prompt,
            messages=messages,
        ) as stream:
            for piece in stream.text_stream:
                if first_piece_at is None:
                    first_piece_at = time.perf_counter()
                yield piece
            final = stream.get_final_message()
        usage.update(input_tokens=final.usage.input_tokens, output_tokens=final.usage.output_tokens)
    logger.info(
        "AI stream provider=%s model=%s prompt_chars=%d max_tokens=%d first_ms=%s total_ms=%d input_tokens=%d output_tokens=%d",
        config.provider, config.model, len(system_prompt), max_tokens,
        int((first_piece_at - started) * 1000) if first_piece_at else "none",
        int((time.perf_counter() - started) * 1000),
        usage.get("input_tokens", 0), usage.get("output_tokens", 0),
    )


def _openai_url(config: AIConfig) -> str:
    return f"{config.base_url}/chat/completions"


def _openai_headers(config: AIConfig) -> dict:
    return {"Authorization": f"Bearer {config.api_key}", "Content-Type": "application/json"}


def _openai_body(config: AIConfig, system_prompt: str, messages: list[dict], max_tokens: int, stream: bool) -> dict:
    body = {
        "model": config.model,
        "messages": [{"role": "system", "content": system_prompt}] + messages,
        "max_completion_tokens": max_tokens,
        "stream": stream,
    }
    if stream:
        body["stream_options"] = {"include_usage": True}
    return body


def _openai_complete(config: AIConfig, system_prompt: str, messages: list[dict], max_tokens: int) -> AIResult:
    response = httpx.post(_openai_url(config), headers=_openai_headers(config),
                          json=_openai_body(config, system_prompt, messages, max_tokens, stream=False), timeout=60)
    response.raise_for_status()
    data = response.json()
    choices = data.get("choices") or []
    if not choices:
        raise ValueError("the model returned no choices")
    text = (choices[0].get("message", {}).get("content") or "").strip()
    # Some OpenAI-compatible services leave usage out of the reply; the evaluation must not fail for that.
    usage = data.get("usage") or {}
    return AIResult(
        text=text,
        input_tokens=int(usage.get("prompt_tokens") or 0),
        output_tokens=int(usage.get("completion_tokens") or 0),
        mode="live",
        stop_reason=choices[0].get("finish_reason"),
    )


def _openai_stream(config: AIConfig, system_prompt: str, messages: list[dict], usage: dict, max_tokens: int) -> Iterator[str]:
    body = _openai_body(config, system_prompt, messages, max_tokens, stream=True)
    with httpx.stream("POST", _openai_url(config), headers=_openai_headers(config), json=body, timeout=60) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line.startswith("data: "):
                continue
            payload = line[len("data: "):]
            if payload.strip() == "[DONE]":
                break
            chunk = json.loads(payload)
            if chunk.get("usage"):
                usage.update(
                    input_tokens=int(chunk["usage"].get("prompt_tokens") or 0),
                    output_tokens=int(chunk["usage"].get("completion_tokens") or 0),
                )
            for choice in chunk.get("choices", []):
                piece = choice.get("delta", {}).get("content")
                if piece:
                    yield piece


def _offline(messages: list[dict]) -> AIResult:
    last = messages[-1]["content"]
    text = f'Nice try! You said: "{last[:60]}". Can you tell me one more thing about your day?'
    return AIResult(
        text=text,
        input_tokens=len(last) // 4 + 1,
        output_tokens=len(text) // 4 + 1,
        mode="offline",
    )

