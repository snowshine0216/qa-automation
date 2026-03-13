"""
Visual Diff Analyzer - Statistics Calculator
Calculates statistics from analysis results
"""

import json
from collections import defaultdict
from typing import List, Dict

from qm_app.services.visual_diff.data_model import (
    AnalysisResult,
    GroupAnalysisResult,
    GroupedStatistics,
    CategoryFailureDetail,
)
from qm_app.utils.logger import app_logger as logger


class StatisticsCalculator:
    """Calculator for analysis statistics"""

    @staticmethod
    async def calculate_statistics(
        analysis_results: List[AnalysisResult]
    ) -> Dict:
        """
        Calculate manual statistics from analysis results.

        Returns:
            Dictionary containing:
            - total_tests: Total number of tests analyzed
            - failed_tests: Number of tests with issues
            - passed_tests: Number of tests that passed
            - total_differences: Total differences found
            - category_counts: Dict of category -> count
            - category_tests: Dict of category -> list of test IDs
            - severity_distribution: Dict of severity -> count
        """
        try:
            total_tests = len(analysis_results)
            failed_tests = 0
            passed_tests = 0
            needs_human_review = 0
            total_differences = 0
            category_counts = defaultdict(int)
            category_tests = defaultdict(list)
            severity_distribution = defaultdict(int)

            for result in analysis_results:
                # Count test status
                if result.test_likely_passed is False:
                    failed_tests += 1
                elif result.test_likely_passed is True and result.needs_human_review is True:
                    needs_human_review += 1
                else:
                    passed_tests += 1

                # Count total differences
                total_differences += result.total_differences

                # Count severity
                if result.severity:
                    severity_distribution[result.severity.value] += 1

                # Count categories
                test_id = result.test_case.test_id
                for diff in result.differences:
                    category = diff.category.value
                    category_counts[category] += 1
                    if test_id not in category_tests[category]:
                        category_tests[category].append(test_id)

            statistics = {
                "total_tests": total_tests,
                "failed_tests": failed_tests,
                "passed_tests": passed_tests,
                "needs_human_review": needs_human_review,
                "total_differences": total_differences,
                "category_counts": dict(category_counts),
                "category_tests": dict(category_tests),
                "severity_distribution": dict(severity_distribution),
            }

            logger.info(
                f"Statistics calculated: {json.dumps(statistics, indent=2)}")
            return statistics

        except Exception as e:
            logger.error(
                f"Error calculating statistics: {str(e)}", exc_info=True)
            raise

    @staticmethod
    async def calculate_grouped_statistics(
        group_analysis_results: List[GroupAnalysisResult],
        all_analysis_results: List[AnalysisResult],
        progress_callback=None
    ) -> GroupedStatistics:
        """
        Calculate statistics for grouped analysis results.

        Args:
            group_analysis_results: List of grouped analysis results
            all_analysis_results: Flattened list of all analysis results
            progress_callback: Optional async callback to send progress updates during long calculations

        Returns:
            GroupedStatistics containing overall stats and per-group stats with detailed failure information
        """
        try:
            # Calculate overall statistics
            if progress_callback:
                await progress_callback("Calculating overall statistics...")

            overall_stats = await StatisticsCalculator.calculate_statistics(
                all_analysis_results
            )

            # Calculate per-group statistics and aggregate tests_with_issues
            if progress_callback:
                await progress_callback(f"Processing {len(group_analysis_results)} groups...")

            group_stats = []
            total_tests_with_issues = 0  # Aggregate from group results
            for idx, group_result in enumerate(group_analysis_results):
                # Send progress update every 10 groups to keep connection alive
                if progress_callback and idx > 0 and idx % 10 == 0:
                    await progress_callback(f"Processing group statistics: {idx}/{len(group_analysis_results)}")

                group_stat = {
                    "group_name": group_result.test_group.group_name,
                    "group_url": group_result.test_group.group_url,
                    "total_tests": group_result.total_tests,
                    "tests_with_issues": group_result.tests_with_issues,
                    "tests_passed": group_result.tests_passed,
                    "total_differences": group_result.total_differences,
                    "overall_severity": group_result.overall_severity.value if group_result.overall_severity else "LOW",
                }
                group_stats.append(group_stat)

                # Aggregate tests_with_issues from each group
                total_tests_with_issues += group_result.tests_with_issues

            # Track which groups are affected by each category
            if progress_callback:
                await progress_callback("Analyzing category distributions...")

            category_groups = defaultdict(set)
            # Track detailed failure information for each category
            category_details = defaultdict(list)

            total_analysis_count = len(group_analysis_results)
            for group_idx, group_result in enumerate(group_analysis_results):
                # Send progress update every 10 groups during category analysis
                if progress_callback and group_idx > 0 and group_idx % 10 == 0:
                    await progress_callback(f"Analyzing categories: {group_idx}/{total_analysis_count}")

                group_name = group_result.test_group.group_name

                for analysis_result in group_result.analysis_results:
                    test_case_name = analysis_result.test_case.scenario

                    for diff in analysis_result.differences:
                        category_value = diff.category.value
                        category_groups[category_value].add(group_name)

                        # Create detailed failure information
                        failure_detail = CategoryFailureDetail(
                            group_name=group_name,
                            test_case_name=test_case_name,
                            image_name=diff.screenshot_name if diff.screenshot_name else "N/A",
                            screenshot_name=diff.screenshot_name if diff.screenshot_name else "N/A",
                            location_description=diff.location_description,
                            confidence=diff.confidence
                        )
                        category_details[category_value].append(failure_detail)

            # Create GroupedStatistics data model
            if progress_callback:
                await progress_callback("Finalizing statistics...")

            # Use aggregated tests_with_issues from group results for consistent failed_tests count
            # This ensures alignment with how groups are classified (groups with any issues are "likely_failed")
            grouped_statistics = GroupedStatistics(
                total_tests=overall_stats["total_tests"],
                failed_tests=total_tests_with_issues,  # Use aggregated tests_with_issues from groups
                passed_tests=overall_stats["total_tests"] - total_tests_with_issues,  # Calculate passed as total - failed
                needs_review_tests=overall_stats["needs_human_review"],  # Tests that passed but need human review
                total_differences=overall_stats["total_differences"],
                total_groups=len(group_analysis_results),
                category_counts=overall_stats["category_counts"],
                category_tests=overall_stats["category_tests"],
                category_groups={cat: list(groups) for cat, groups in category_groups.items()},
                category_details=dict(category_details),
                severity_distribution=overall_stats["severity_distribution"],
                group_stats=group_stats
            )

            logger.info(
                f"Grouped statistics calculated: {len(group_analysis_results)} groups, "
                f"{total_tests_with_issues} tests with issues (from group results), "
                f"{len(category_details)} categories with detailed failures"
            )
            return grouped_statistics

        except Exception as e:
            logger.error(
                f"Error calculating grouped statistics: {str(e)}", exc_info=True)
            raise
