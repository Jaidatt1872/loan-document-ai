import json
import logging
import time
from typing import TypeVar

from pydantic import BaseModel
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.config import get_settings
from app.services.llm.base import BaseLLMProvider, LLMResponse

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)

# Approximate token pricing (USD per 1M tokens) for observability cost estimation
MODEL_PRICING_PER_1M: dict[str, tuple[float, float]] = {
    "gemini-2.5-flash": (0.15, 0.60),
    "gemini-2.5-pro": (1.25, 5.00),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
}


def estimate_cost_usd(model_name: str, prompt_tokens: int, completion_tokens: int) -> float:
    input_rate, output_rate = MODEL_PRICING_PER_1M.get(model_name, (0.20, 0.80))
    return round((prompt_tokens * input_rate + completion_tokens * output_rate) / 1_000_000, 6)


class GeminiProvider(BaseLLMProvider):
    """Google Gemini provider built on the official google-genai SDK."""

    provider_name = "gemini"

    def __init__(self, api_key: str, model_name: str = "gemini-2.5-flash") -> None:
        from google import genai

        self.model_name = model_name
        self._client = genai.Client(api_key=api_key)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    )
    def generate_text(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
    ) -> LLMResponse:
        from google.genai import types

        start = time.perf_counter()
        response = self._client.models.generate_content(
            model=self.model_name,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=temperature,
            ),
        )
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        usage = getattr(response, "usage_metadata", None)
        prompt_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
        completion_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)
        total_tokens = int(getattr(usage, "total_token_count", prompt_tokens + completion_tokens) or 0)

        return LLMResponse(
            content=response.text or "",
            provider=self.provider_name,
            model_name=self.model_name,
            latency_ms=latency_ms,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            estimated_cost_usd=estimate_cost_usd(self.model_name, prompt_tokens, completion_tokens),
        )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    )
    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[T],
        temperature: float = 0.0,
    ) -> LLMResponse:
        from google.genai import types

        start = time.perf_counter()
        response = self._client.models.generate_content(
            model=self.model_name,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=temperature,
                response_mime_type="application/json",
                response_schema=response_schema,
            ),
        )
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        raw_text = response.text or "{}"
        parsed = response_schema.model_validate_json(raw_text)

        usage = getattr(response, "usage_metadata", None)
        prompt_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
        completion_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)
        total_tokens = int(getattr(usage, "total_token_count", prompt_tokens + completion_tokens) or 0)

        return LLMResponse(
            content=raw_text,
            parsed=parsed,
            provider=self.provider_name,
            model_name=self.model_name,
            latency_ms=latency_ms,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            estimated_cost_usd=estimate_cost_usd(self.model_name, prompt_tokens, completion_tokens),
        )


class OpenAICompatibleProvider(BaseLLMProvider):
    """OpenAI-compatible provider adapter for multi-provider extensibility."""

    provider_name = "openai"

    def __init__(self, api_key: str, model_name: str = "gpt-4o-mini", base_url: str | None = None) -> None:
        from openai import OpenAI

        self.model_name = model_name
        self._client = OpenAI(api_key=api_key, base_url=base_url)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    )
    def generate_text(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
    ) -> LLMResponse:
        start = time.perf_counter()
        completion = self._client.chat.completions.create(
            model=self.model_name,
            temperature=temperature,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        text = completion.choices[0].message.content or ""
        usage = completion.usage
        prompt_tokens = int(usage.prompt_tokens) if usage else 0
        completion_tokens = int(usage.completion_tokens) if usage else 0
        total_tokens = int(usage.total_tokens) if usage else prompt_tokens + completion_tokens

        return LLMResponse(
            content=text,
            provider=self.provider_name,
            model_name=self.model_name,
            latency_ms=latency_ms,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            estimated_cost_usd=estimate_cost_usd(self.model_name, prompt_tokens, completion_tokens),
        )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    )
    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[T],
        temperature: float = 0.0,
    ) -> LLMResponse:
        schema_json = json.dumps(response_schema.model_json_schema())
        augmented_system = (
            f"{system_prompt}\n\nRespond ONLY with valid JSON matching this schema:\n{schema_json}"
        )
        start = time.perf_counter()
        completion = self._client.chat.completions.create(
            model=self.model_name,
            temperature=temperature,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": augmented_system},
                {"role": "user", "content": user_prompt},
            ],
        )
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        raw_text = completion.choices[0].message.content or "{}"
        parsed = response_schema.model_validate_json(raw_text)
        usage = completion.usage
        prompt_tokens = int(usage.prompt_tokens) if usage else 0
        completion_tokens = int(usage.completion_tokens) if usage else 0
        total_tokens = int(usage.total_tokens) if usage else prompt_tokens + completion_tokens

        return LLMResponse(
            content=raw_text,
            parsed=parsed,
            provider=self.provider_name,
            model_name=self.model_name,
            latency_ms=latency_ms,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            estimated_cost_usd=estimate_cost_usd(self.model_name, prompt_tokens, completion_tokens),
        )


def get_llm_provider() -> BaseLLMProvider | None:
    """Instantiate the configured LLM provider if credentials are present."""
    settings = get_settings()
    provider = settings.llm_provider.lower()
    if provider == "gemini" and settings.gemini_api_key:
        return GeminiProvider(api_key=settings.gemini_api_key, model_name=settings.gemini_model)
    if provider == "openai" and settings.openai_api_key:
        return OpenAICompatibleProvider(
            api_key=settings.openai_api_key,
            model_name=settings.openai_model,
            base_url=settings.openai_base_url,
        )
    return None
