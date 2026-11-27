from sqlalchemy.orm import Session

from app.models.monitoring import ModelMetric
from app.services.llm.base import LLMResponse


def record_model_metric(
    db: Session,
    *,
    operation: str,
    response: LLMResponse | None = None,
    provider: str = "unknown",
    model_name: str = "unknown",
    latency_ms: float = 0.0,
    applicant_id: str | None = None,
    document_id: str | None = None,
    success: bool = True,
    error_message: str | None = None,
) -> ModelMetric:
    """Persist LLM invocation telemetry to model_metrics."""
    metric = ModelMetric(
        provider=response.provider if response else provider,
        model_name=response.model_name if response else model_name,
        operation=operation,
        applicant_id=applicant_id,
        document_id=document_id,
        latency_ms=response.latency_ms if response else latency_ms,
        prompt_tokens=response.prompt_tokens if response else 0,
        completion_tokens=response.completion_tokens if response else 0,
        total_tokens=response.total_tokens if response else 0,
        estimated_cost_usd=response.estimated_cost_usd if response else 0.0,
        success=success,
        error_message=error_message,
    )
    db.add(metric)
    db.flush()
    return metric
