from __future__ import annotations

from collections.abc import Sequence

import structlog
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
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


def extract_ai_text(message: AIMessage) -> str:
    """Normalize string or multipart content blocks from AIMessage into plain text."""
    content = message.content
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and "text" in block:
                parts.append(str(block["text"]))
        return "\n".join(p for p in parts if p).strip()
    return str(content).strip()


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

    def _build_chat_model(self, model_name: str) -> ChatGoogleGenerativeAI:
        api_key = self._settings.gemini_api_key.strip()
        if not api_key:
            raise DomainValidationError(
                "GEMINI_API_KEY is not configured. Set it in `.env` before calling Genie."
            )
        return ChatGoogleGenerativeAI(
            model=model_name,
            google_api_key=SecretStr(api_key),
            temperature=self._settings.genie_temperature,
            timeout=self._settings.genie_timeout_seconds,
            max_retries=self._settings.genie_max_retries,
        )

    async def invoke_with_tools(
        self,
        messages: Sequence[BaseMessage],
        tools: Sequence[BaseTool],
    ) -> tuple[AIMessage, str]:
        """Invoke primary Gemini model with tools, falling back cleanly on model/quota failure."""
        if self._override_model is not None:
            bound = self._override_model.bind_tools(list(tools)) if tools else self._override_model
            result = await bound.ainvoke(list(messages))
            assert isinstance(result, AIMessage)
            model_id = str(getattr(self._override_model, "model_name", "test-model"))
            return result, model_id

        candidates = [self._settings.genie_primary_model]
        fallback = self._settings.genie_fallback_model.strip()
        if fallback and fallback not in candidates:
            candidates.append(fallback)

        last_exc: Exception | None = None
        for idx, model_name in enumerate(candidates):
            try:
                model = self._build_chat_model(model_name)
                bound = model.bind_tools(list(tools)) if tools else model
                result = await bound.ainvoke(list(messages))
                assert isinstance(result, AIMessage)
                return result, model_name
            except Exception as exc:
                last_exc = exc
                logger.warning(
                    "gemini_invocation_failed",
                    model=model_name,
                    attempt=idx + 1,
                    has_fallback=(idx + 1 < len(candidates)),
                    error=str(exc),
                )

        assert last_exc is not None
        raise last_exc
