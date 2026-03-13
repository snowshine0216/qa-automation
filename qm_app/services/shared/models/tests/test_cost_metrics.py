"""
Unit tests for shared ActivitySummaryCostMetrics class.

This shared component is used by both GitHub and Jira activity summary services.
Tests verify correct behavior for cost tracking and aggregation.
"""

import pytest
from qm_app.services.shared.models.cost_metrics import (
    ActivitySummaryCostMetrics,
    DEFAULT_LLM_MODEL,
    MODEL_PRICING,
    GPT4O_INPUT_COST_PER_MILLION,
    GPT4O_OUTPUT_COST_PER_MILLION,
)


class TestActivitySummaryCostMetrics:
    """Tests for shared ActivitySummaryCostMetrics class."""

    def test_to_dict_includes_all_fields(self):
        """Verify to_dict includes all cost metric fields."""
        metrics = ActivitySummaryCostMetrics(
            prompt_tokens=500,
            completion_tokens=200,
            total_tokens=700,
            llm_calls_count=2,
            response_time_total_ms=3000,
            model_used="gpt-4o",
            input_cost_usd=0.00125,
            output_cost_usd=0.002,
            estimated_cost_usd=0.00325
        )

        result = metrics.to_dict()

        assert result['prompt_tokens'] == 500
        assert result['completion_tokens'] == 200
        assert result['total_tokens'] == 700
        assert result['llm_calls_count'] == 2
        assert result['response_time_total_ms'] == 3000
        assert result['model_used'] == "gpt-4o"
        assert result['input_cost_usd'] == 0.00125
        assert result['output_cost_usd'] == 0.002
        assert result['estimated_cost_usd'] == 0.00325

    def test_add_metrics_aggregates_correctly(self):
        """Verify add_metrics sums all fields correctly."""
        metrics1 = ActivitySummaryCostMetrics(
            prompt_tokens=100,
            completion_tokens=50,
            total_tokens=150,
            llm_calls_count=1,
            response_time_total_ms=1000,
            input_cost_usd=0.001,
            output_cost_usd=0.002,
            estimated_cost_usd=0.003,
            model_used="gpt-4o"
        )
        metrics2 = ActivitySummaryCostMetrics(
            prompt_tokens=200,
            completion_tokens=100,
            total_tokens=300,
            llm_calls_count=1,
            response_time_total_ms=2000,
            input_cost_usd=0.002,
            output_cost_usd=0.004,
            estimated_cost_usd=0.006,
            model_used="gpt-4o"
        )

        result = metrics1.add_metrics(metrics2)

        # Verify aggregation
        assert result.prompt_tokens == 300
        assert result.completion_tokens == 150
        assert result.total_tokens == 450
        assert result.llm_calls_count == 2
        assert result.response_time_total_ms == 3000
        assert abs(result.input_cost_usd - 0.003) < 0.0000001
        assert abs(result.output_cost_usd - 0.006) < 0.0000001
        assert abs(result.estimated_cost_usd - 0.009) < 0.0000001
        # Verify returns self for chaining
        assert result is metrics1

    def test_add_metrics_preserves_model_used(self):
        """Verify model_used is preserved from first non-empty value."""
        metrics1 = ActivitySummaryCostMetrics(model_used="gpt-4o")
        metrics2 = ActivitySummaryCostMetrics(model_used="gpt-4-turbo")

        metrics1.add_metrics(metrics2)

        assert metrics1.model_used == "gpt-4o"  # First value preserved

    def test_add_metrics_fills_empty_model(self):
        """Verify empty model_used is filled from other."""
        metrics1 = ActivitySummaryCostMetrics(model_used="")
        metrics2 = ActivitySummaryCostMetrics(model_used="gpt-4o")

        metrics1.add_metrics(metrics2)

        assert metrics1.model_used == "gpt-4o"

    def test_empty_factory(self):
        """Verify empty() creates zero-initialized metrics."""
        metrics = ActivitySummaryCostMetrics.empty()

        assert metrics.prompt_tokens == 0
        assert metrics.completion_tokens == 0
        assert metrics.total_tokens == 0
        assert metrics.llm_calls_count == 0
        assert metrics.estimated_cost_usd == 0.0
        assert metrics.model_used == ""

    def test_from_llm_response_openai_format(self):
        """Verify from_llm_response handles OpenAI format."""
        metadata = {
            'usage': {
                'prompt_tokens': 500,
                'completion_tokens': 200
            }
        }

        metrics = ActivitySummaryCostMetrics.from_llm_response(
            response_metadata=metadata,
            response_time_ms=1500,
            model="gpt-4o"
        )

        assert metrics.prompt_tokens == 500
        assert metrics.completion_tokens == 200
        assert metrics.total_tokens == 700
        assert metrics.llm_calls_count == 1
        assert metrics.response_time_total_ms == 1500
        assert metrics.model_used == "gpt-4o"
        # Verify cost calculation: $2.50/1M input, $10.00/1M output
        expected_input_cost = (500 / 1_000_000) * GPT4O_INPUT_COST_PER_MILLION
        expected_output_cost = (200 / 1_000_000) * GPT4O_OUTPUT_COST_PER_MILLION
        assert abs(metrics.input_cost_usd - expected_input_cost) < 0.0000001
        assert abs(metrics.output_cost_usd - expected_output_cost) < 0.0000001
        assert abs(metrics.estimated_cost_usd - (expected_input_cost + expected_output_cost)) < 0.0000001

    def test_from_llm_response_alternative_format(self):
        """Verify from_llm_response handles alternative token_usage format."""
        metadata = {
            'token_usage': {
                'input_tokens': 300,
                'output_tokens': 150
            }
        }

        metrics = ActivitySummaryCostMetrics.from_llm_response(
            response_metadata=metadata,
            response_time_ms=1000,
            model="gpt-4o"
        )

        assert metrics.prompt_tokens == 300
        assert metrics.completion_tokens == 150
        assert metrics.total_tokens == 450

    def test_from_llm_response_empty_usage(self):
        """Verify from_llm_response handles missing usage data."""
        metrics = ActivitySummaryCostMetrics.from_llm_response(
            response_metadata={},
            response_time_ms=100,
            model="test-model"
        )

        assert metrics.prompt_tokens == 0
        assert metrics.completion_tokens == 0
        assert metrics.total_tokens == 0
        assert metrics.llm_calls_count == 1  # Still counts as a call
        # Falls back to default model pricing
        assert metrics.model_used == "test-model"

    def test_method_chaining(self):
        """Verify add_metrics supports method chaining."""
        m1 = ActivitySummaryCostMetrics(prompt_tokens=100)
        m2 = ActivitySummaryCostMetrics(prompt_tokens=200)
        m3 = ActivitySummaryCostMetrics(prompt_tokens=300)

        result = m1.add_metrics(m2).add_metrics(m3)

        assert result.prompt_tokens == 600
        assert result is m1


class TestCostMetricsConstants:
    """Tests for cost metrics constants."""

    def test_default_model_defined(self):
        """Verify default model is defined."""
        assert DEFAULT_LLM_MODEL == "gpt-4o"

    def test_model_pricing_has_gpt4o(self):
        """Verify GPT-4o pricing is configured."""
        assert "gpt-4o" in MODEL_PRICING
        assert MODEL_PRICING["gpt-4o"]["input_cost_per_million"] == 2.50
        assert MODEL_PRICING["gpt-4o"]["output_cost_per_million"] == 10.00

    def test_model_pricing_has_gpt4_turbo(self):
        """Verify GPT-4-turbo pricing is configured."""
        assert "gpt-4-turbo" in MODEL_PRICING


class TestCostMetricsCompatibility:
    """Tests to verify compatibility between GitHub and Jira services."""

    def test_github_service_compatibility(self):
        """
        Verify shared metrics work with GitHub service patterns.

        GitHub service uses fields: prompt_tokens, completion_tokens, total_tokens,
        llm_calls_count, response_time_total_ms, input_cost_usd, output_cost_usd.
        """
        # Simulate GitHub service usage
        metrics = ActivitySummaryCostMetrics.from_llm_response(
            response_metadata={'usage': {'prompt_tokens': 1000, 'completion_tokens': 500}},
            response_time_ms=2000,
            model="gpt-4o"
        )

        # Verify all GitHub-expected fields
        assert hasattr(metrics, 'prompt_tokens')
        assert hasattr(metrics, 'completion_tokens')
        assert hasattr(metrics, 'total_tokens')
        assert hasattr(metrics, 'llm_calls_count')
        assert hasattr(metrics, 'response_time_total_ms')
        assert hasattr(metrics, 'input_cost_usd')
        assert hasattr(metrics, 'output_cost_usd')

    def test_jira_service_compatibility(self):
        """
        Verify shared metrics work with Jira service patterns.

        Jira service uses the shared model with unified naming.
        """
        # Simulate Jira service usage
        metrics = ActivitySummaryCostMetrics(
            prompt_tokens=500,
            completion_tokens=200,
            llm_calls_count=1,
            estimated_cost_usd=0.005,
            model_used="gpt-4o"
        )

        # Verify Jira-expected field mappings
        assert metrics.prompt_tokens == 500
        assert metrics.completion_tokens == 200
        assert metrics.llm_calls_count == 1
        assert metrics.estimated_cost_usd == 0.005
        assert metrics.model_used == "gpt-4o"
