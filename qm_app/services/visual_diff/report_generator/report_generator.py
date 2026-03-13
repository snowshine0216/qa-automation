"""
Visual Diff Analyzer - Report Generator Service
Main orchestrator for generating visual diff analysis reports
"""

from typing import List

from qm_app.services.visual_diff.data_model import (
    GroupAnalysisResult,
    GroupedStatistics,
)
from qm_app.services.visual_diff.report_generator.statistics_calculator import StatisticsCalculator
from qm_app.utils.logger import app_logger as logger


class ReportGeneratorService:
    """Main service for generating visual diff analysis reports"""

    def __init__(self):
        # No LLM service needed - removed GPT summary
        pass

    async def generate_grouped_statistics(
        self,
        group_analysis_results: List[GroupAnalysisResult],
        report_url: str,
        progress_callback=None,
    ) -> GroupedStatistics:
        """
        Generate grouped statistics for visual diff analysis results.

        Args:
            group_analysis_results: List of grouped analysis results from vision AI
            report_url: URL of the test report
            progress_callback: Optional async callback to send progress updates

        Returns:
            GroupedStatistics with overall and per-group statistics
        """
        try:
            logger.info(
                f"Starting grouped summary for {len(group_analysis_results)} test groups")

            # Flatten all analysis results for overall statistics
            all_analysis_results = []
            for group_result in group_analysis_results:
                all_analysis_results.extend(group_result.analysis_results)

            # Calculate statistics (overall and per-group)
            logger.info("Calculating grouped statistics...")
            if progress_callback:
                await progress_callback("Calculating grouped statistics...")

            statistics = await StatisticsCalculator.calculate_grouped_statistics(
                group_analysis_results, all_analysis_results, progress_callback
            )

            # NEW: Aggregate cost metrics from all AnalysisResults
            logger.info("Aggregating cost metrics...")
            cost_metrics = None
            total_prompt_tokens = 0
            total_completion_tokens = 0
            total_cost = 0.0
            total_response_time = 0
            model_used = ""
            test_count = len(all_analysis_results)

            for result in all_analysis_results:
                if result.usage_metrics:
                    # usage_metrics is already a dict (aggregated by get_aggregated_usage_metrics())
                    metrics = result.usage_metrics if isinstance(result.usage_metrics, dict) else result.get_aggregated_usage_metrics()
                    if metrics:
                        total_prompt_tokens += metrics.get('prompt_tokens', 0)
                        total_completion_tokens += metrics.get('completion_tokens', 0)
                        total_cost += metrics.get('estimated_cost_usd', 0.0)
                        total_response_time += metrics.get('response_time_ms', 0)
                        if not model_used:
                            model_used = metrics.get('model_used', '')

            # Create cost_metrics dict if we have data
            if total_prompt_tokens > 0 or total_completion_tokens > 0:
                cost_metrics = {
                    'prompt_tokens': total_prompt_tokens,
                    'completion_tokens': total_completion_tokens,
                    'total_tokens': total_prompt_tokens + total_completion_tokens,
                    'response_time_ms': total_response_time,
                    'model_used': model_used,
                    'estimated_cost_usd': round(total_cost, 8),
                    'test_count': test_count,
                }
                logger.info(f"Cost metrics aggregated: {total_cost:.8f} USD for {test_count} tests")

            # Attach cost_metrics to statistics object
            statistics.cost_metrics = cost_metrics

            logger.info(
                "Successfully generated grouped report ")
            return statistics

        except Exception as e:
            logger.error(
                f"Error in generate_grouped_statistics: {str(e)}", exc_info=True)
            raise

    async def close(self):
        """Close resources - no-op after removing LLM service"""
        logger.info("ReportGeneratorService closed")


# Backward compatibility alias
async def summarize_and_classify_grouped_results(*args, **kwargs):
    """Backward compatibility wrapper"""
    service = ReportGeneratorService()
    try:
        return await service.generate_grouped_statistics(*args, **kwargs)
    finally:
        await service.close()
