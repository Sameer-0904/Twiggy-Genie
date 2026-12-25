from __future__ import annotations

import asyncio
import re
from collections.abc import Awaitable, Callable, Sequence
from typing import Any

import structlog
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    BaseMessage,
    HumanMessage,
    SystemMessage,
)
from langchain_core.tools import BaseTool
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import SecretStr

from twiggy.config.settings import Settings
from twiggy.domain.exceptions import DomainValidationError

logger = structlog.get_logger(__name__)


def extract_usage_tokens(message: AIMessage) -> tuple[int, int, int]:
    """Extract (input_tokens, output_tokens, total_tokens) from AIMessage metadata."""
    meta = getattr(message, "usage_metadata", None) or {}
    if isinstance(meta, dict):
        inp = int(meta.get("input_tokens", 0) or 0)
        out = int(meta.get("output_tokens", 0) or 0)
        total = int(meta.get("total_tokens", inp + out) or 0)
        return inp, out, total
    return 0, 0, 0


def _extract_content_text(content: object, *, strip_whitespace: bool = True) -> str:
    """Extract plain text from string or multipart Gemini content blocks."""
    if isinstance(content, str):
        return content.strip() if strip_whitespace else content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and "text" in block:
                parts.append(str(block["text"]))
        separator = "\n" if strip_whitespace else ""
        joined = separator.join(p for p in parts if p)
        return joined.strip() if strip_whitespace else joined
    text = str(content)
    return text.strip() if strip_whitespace else text


def extract_ai_text(message: AIMessage) -> str:
    """Normalize string or multipart content blocks from AIMessage into plain text."""
    return _extract_content_text(message.content, strip_whitespace=True)


class GeminiModelRouter:
    """Gemini tool-calling LLM router with automatic primary-to-fallback failover."""

    def __init__(
        self,
        settings: Settings,
        *,
        override_model: BaseChatModel | None = None,
    ) -> None:
        self._settings = settings
        self._override_model = override_model
        self._model_cache: dict[str, ChatGoogleGenerativeAI] = {}

    def _build_chat_model(self, model_name: str) -> ChatGoogleGenerativeAI:
        api_key = self._settings.gemini_api_key.strip()
        if not api_key:
            raise DomainValidationError(
                "GEMINI_API_KEY is not configured. Set it in `.env` before calling Genie."
            )
        cached = self._model_cache.get(model_name)
        if cached is not None:
            return cached
        model = ChatGoogleGenerativeAI(
            model=model_name,
            google_api_key=SecretStr(api_key),
            temperature=self._settings.genie_temperature,
            timeout=self._settings.genie_timeout_seconds,
            max_retries=self._settings.genie_max_retries,
        )
        self._model_cache[model_name] = model
        return model

    def _candidate_models(self) -> list[str]:
        candidates = [self._settings.genie_primary_model]
        fallback = self._settings.genie_fallback_model.strip()
        if fallback and fallback not in candidates:
            candidates.append(fallback)
        return candidates

    async def _consume_stream(
        self,
        bound: Any,
        messages: Sequence[BaseMessage],
        on_token: Callable[[str], Awaitable[None]] | None,
    ) -> tuple[AIMessage, bool]:
        agg: AIMessageChunk | None = None
        streamed_text = False
        async for chunk in bound.astream(list(messages)):
            if isinstance(chunk, AIMessageChunk):
                combined = chunk if agg is None else agg + chunk
                if isinstance(combined, AIMessageChunk):
                    agg = combined
                has_tool_chunk = bool(
                    getattr(chunk, "tool_call_chunks", None)
                    or getattr(chunk, "tool_calls", None)
                )
                if not has_tool_chunk:
                    delta = _extract_content_text(chunk.content, strip_whitespace=False)
                    if delta and on_token is not None:
                        await on_token(delta)
                        streamed_text = True
            elif isinstance(chunk, AIMessage):
                delta = _extract_content_text(chunk.content, strip_whitespace=False)
                if delta and not getattr(chunk, "tool_calls", None) and on_token is not None:
                    await on_token(delta)
                    streamed_text = True
                return chunk, streamed_text

        if agg is None:
            return AIMessage(content=""), False

        final_msg = AIMessage(
            content=agg.content,
            tool_calls=list(getattr(agg, "tool_calls", None) or []),
            usage_metadata=getattr(agg, "usage_metadata", None),
            additional_kwargs=dict(getattr(agg, "additional_kwargs", None) or {}),
            response_metadata=dict(getattr(agg, "response_metadata", None) or {}),
            id=getattr(agg, "id", None),
        )
        return final_msg, streamed_text

    async def stream_with_tools(
        self,
        messages: Sequence[BaseMessage],
        tools: Sequence[BaseTool],
        *,
        on_token: Callable[[str], Awaitable[None]] | None = None,
    ) -> tuple[AIMessage, str, bool]:
        """Stream primary Gemini model output token-by-token, failing over if startup fails."""
        if self._override_model is not None:
            bound = self._override_model.bind_tools(list(tools)) if tools else self._override_model
            result, streamed_text = await self._consume_stream(bound, messages, on_token)
            model_id = str(getattr(self._override_model, "model_name", "test-model"))
            return result, model_id, streamed_text

        candidates = self._candidate_models()
        last_exc: Exception | None = None
        for idx, model_name in enumerate(candidates):
            streamed_any = False
            async def _track_token(
                delta: str,
                _cb: Callable[[str], Awaitable[None]] | None = on_token,
            ) -> None:
                nonlocal streamed_any
                streamed_any = True
                if _cb is not None:
                    await _cb(delta)

            try:
                model = self._build_chat_model(model_name)
                bound = model.bind_tools(list(tools)) if tools else model
                result, streamed_text = await asyncio.wait_for(
                    self._consume_stream(
                        bound,
                        messages,
                        _track_token if on_token is not None else None,
                    ),
                    timeout=float(self._settings.genie_timeout_seconds) + 4.0,
                )
                return result, model_name, streamed_text
            except Exception as exc:
                last_exc = exc
                logger.warning(
                    "gemini_stream_failed",
                    model=model_name,
                    attempt=idx + 1,
                    streamed_any=streamed_any,
                    has_fallback=(idx + 1 < len(candidates) and not streamed_any),
                    error=str(exc),
                )
                if streamed_any:
                    raise

        assert last_exc is not None
        raise last_exc

    async def invoke_with_tools(
        self,
        messages: Sequence[BaseMessage],
        tools: Sequence[BaseTool],
    ) -> tuple[AIMessage, str]:
        """Invoke primary Gemini model with tools, falling back cleanly on model/quota failure."""
        result, model_name, _ = await self.stream_with_tools(messages, tools)
        return result, model_name

    async def generate_short_title(
        self,
        *,
        user_message: str,
        diet: str,
        city: str,
    ) -> str | None:
        """Ask Gemini for a crisp 2-4 word sidebar title based on user's prompt."""
        if self._override_model is not None or not self._settings.gemini_api_key.strip():
            return None

        sys_prompt = (
            "Read the user's food ordering prompt and create a punchy, appetizing 2 to 4 word "
            "sidebar chat title describing their craving (examples: 'Spicy Veg Under ₹300', "
            "'Jain Feasts Nearby', 'Chef Spicy Veg Pick', 'Creamy Biryani Craving'). "
            "Do NOT use numbered restaurant names unless the user typed them. "
            "Output ONLY 2 to 4 words in Title Case with zero quotes or markdown."
        )
        prompt = f"Profile: {diet}, {city}\nPrompt: {user_message.strip()[:240]}"
        candidates = [self._settings.genie_primary_model]
        fallback = self._settings.genie_fallback_model.strip()
        if fallback and fallback not in candidates:
            candidates.append(fallback)

        for model_name in candidates:
            try:
                model = ChatGoogleGenerativeAI(
                    model=model_name,
                    google_api_key=SecretStr(self._settings.gemini_api_key.strip()),
                    temperature=0.35,
                    max_output_tokens=64,
                    timeout=10,
                    max_retries=0,
                )
                msg = await asyncio.wait_for(
                    model.ainvoke(
                        [SystemMessage(content=sys_prompt), HumanMessage(content=prompt)]
                    ),
                    timeout=3.5,
                )
                assert isinstance(msg, AIMessage)
                raw = extract_ai_text(msg)
                cleaned = re.sub(r"[\"'`*_#:\n\r]+", " ", raw)
                words = [w for w in cleaned.split() if w][:4]
                title = " ".join(words).strip(" .,-–—")
                if title and len(title) >= 3:
                    return title[:44]
            except Exception as exc:
                logger.warning("gemini_title_generation_failed", model=model_name, error=str(exc))
        return None
