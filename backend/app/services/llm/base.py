from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass
class LLMResponse:
    content: str
    provider: str
    model_name: str
    latency_ms: float
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost_usd: float = 0.0
    parsed: Any = field(default=None)


class BaseLLMProvider(ABC):
    """Abstract interface for interchangeable LLM providers (Gemini, OpenAI-compatible, etc.)."""

    provider_name: str
    model_name: str

    @abstractmethod
    def generate_text(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
    ) -> LLMResponse:
        """Generate a plain-text completion."""

    @abstractmethod
    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[T],
        temperature: float = 0.0,
    ) -> LLMResponse:
        """Generate a response validated against a Pydantic BaseModel schema."""
