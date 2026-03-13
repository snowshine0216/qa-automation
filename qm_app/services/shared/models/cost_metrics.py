"""
Shared LLM Cost Metrics Model

This module contains the ActivitySummaryCostMetrics class used by both
GitHub and Jira activity summary services for tracking LLM usage and costs.

Usage:
    from qm_app.services.shared.models.cost_metrics import ActivitySummaryCostMetrics

    # Create empty metrics
    metrics = ActivitySummaryCostMetrics()

    # Create from LLM response
    metrics = ActivitySummaryCostMetrics.from_llm_response(
        response_metadata=llm_response_metadata,
        response_time_ms=elapsed_ms,
        model="gpt-4o"
    )

    # Aggregate metrics
    total_metrics.add_metrics(other_metrics)
"""

from dataclasses import dataclass
from typing import Dict, Any


# =============================================================================
# CENTRALIZED COST CONSTANTS
# =============================================================================
# These constants define LLM pricing per 1 million tokens.
# Update these values when pricing changes.

# Default model name (can be overridden by config)
DEFAULT_LLM_MODEL = "gpt-4o"

# GPT-4o pricing (as of 2026)
GPT4O_INPUT_COST_PER_MILLION = 2.50    # USD per 1M input tokens
GPT4O_OUTPUT_COST_PER_MILLION = 10.00  # USD per 1M output tokens

# Model-specific pricing map (extensible for future models)
MODEL_PRICING = {
    "gpt-4o": {
        "input_cost_per_million": GPT4O_INPUT_COST_PER_MILLION,
        "output_cost_per_million": GPT4O_OUTPUT_COST_PER_MILLION,
    },
    "gpt-4-turbo": {
        "input_cost_per_million": 10.00,
        "output_cost_per_million": 30.00,
    },
    # Add more models as needed
}


# =============================================================================
# COST METRICS DATACLASS
# =============================================================================


@dataclass
class ActivitySummaryCostMetrics:
    """
    LLM usage and cost tracking metrics for activity summarization services.

    Shared between GitHubActivitySummaryService and JiraActivitySummaryService.

    Attributes:
        prompt_tokens: Total input/prompt tokens across all LLM calls
        completion_tokens: Total output/completion tokens across all LLM calls
        total_tokens: Sum of prompt and completion tokens
        llm_calls_count: Number of LLM API calls made
        response_time_total_ms: Total time spent on LLM calls (milliseconds)
        model_used: LLM model identifier (e.g., "gpt-4o")
        input_cost_usd: Cost for input tokens
        output_cost_usd: Cost for output tokens
        estimated_cost_usd: Total estimated cost in USD

    Example:
        >>> metrics = ActivitySummaryCostMetrics.from_llm_response(
        ...     response_metadata={'usage': {'prompt_tokens': 500, 'completion_tokens': 200}},
        ...     response_time_ms=1500,
        ...     model="gpt-4o"
        ... )
        >>> print(f"Cost: ${metrics.estimated_cost_usd:.6f}")
    """
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    llm_calls_count: int = 0
    response_time_total_ms: int = 0
    model_used: str = ""
    input_cost_usd: float = 0.0
    output_cost_usd: float = 0.0
    estimated_cost_usd: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'prompt_tokens': self.prompt_tokens,
            'completion_tokens': self.completion_tokens,
            'total_tokens': self.total_tokens,
            'llm_calls_count': self.llm_calls_count,
            'response_time_total_ms': self.response_time_total_ms,
            'model_used': self.model_used,
            'input_cost_usd': self.input_cost_usd,
            'output_cost_usd': self.output_cost_usd,
            'estimated_cost_usd': self.estimated_cost_usd,
        }

    def add_metrics(self, other: 'ActivitySummaryCostMetrics') -> 'ActivitySummaryCostMetrics':
        """
        Aggregate metrics from another instance (mutates self).

        Args:
            other: Another ActivitySummaryCostMetrics to add

        Returns:
            self (for method chaining)
        """
        self.prompt_tokens += other.prompt_tokens
        self.completion_tokens += other.completion_tokens
        self.total_tokens += other.total_tokens
        self.llm_calls_count += other.llm_calls_count
        self.response_time_total_ms += other.response_time_total_ms
        self.input_cost_usd += other.input_cost_usd
        self.output_cost_usd += other.output_cost_usd
        self.estimated_cost_usd += other.estimated_cost_usd
        # Keep existing model_used (typically they should be the same)
        if not self.model_used and other.model_used:
            self.model_used = other.model_used
        return self

    @classmethod
    def empty(cls) -> 'ActivitySummaryCostMetrics':
        """Create an empty metrics instance with zeros."""
        return cls()

    @classmethod
    def from_llm_response(
        cls,
        response_metadata: Dict[str, Any],
        response_time_ms: int = 0,
        model: str = ""
    ) -> 'ActivitySummaryCostMetrics':
        """
        Factory method to create from LLM response metadata.

        Supports multiple LLM provider formats (OpenAI, Azure OpenAI, OpenRouter).

        Args:
            response_metadata: Metadata from LLM response containing usage info
            response_time_ms: Response time in milliseconds
            model: Model name used (e.g., "gpt-4o")

        Returns:
            ActivitySummaryCostMetrics with populated fields

        Example:
            >>> # OpenAI format
            >>> metadata = {'usage': {'prompt_tokens': 500, 'completion_tokens': 200}}
            >>> metrics = ActivitySummaryCostMetrics.from_llm_response(metadata, 1500, "gpt-4o")
        """
        # Extract usage from metadata (format varies by LLM provider)
        usage = response_metadata.get('usage', response_metadata.get('token_usage', {}))

        prompt_tokens = usage.get('prompt_tokens', usage.get('input_tokens', 0))
        completion_tokens = usage.get('completion_tokens', usage.get('output_tokens', 0))
        total_tokens = prompt_tokens + completion_tokens

        # Get model-specific pricing (use centralized constants)
        model_key = model or DEFAULT_LLM_MODEL
        pricing = MODEL_PRICING.get(model_key, MODEL_PRICING[DEFAULT_LLM_MODEL])

        input_cost = (prompt_tokens / 1_000_000) * pricing["input_cost_per_million"]
        output_cost = (completion_tokens / 1_000_000) * pricing["output_cost_per_million"]

        return cls(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            llm_calls_count=1,
            response_time_total_ms=response_time_ms,
            model_used=model_key,
            input_cost_usd=input_cost,
            output_cost_usd=output_cost,
            estimated_cost_usd=input_cost + output_cost,
        )
