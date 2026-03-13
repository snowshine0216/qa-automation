"""
Unit Tests for Image Processor Helper Functions

Tests the functional programming helper functions:
- aggregate_image_results()
- calculate_group_statistics()
"""
import pytest
import time
from typing import List
from unittest.mock import patch, MagicMock
from qm_app.services.visual_diff.data_model import (
    ImageModel,
    ImageAnalysisResult,
    AnalysisResult,
    TestCase,
    TestGroup,
    DifferenceDetail,
    DifferenceCategory,
    SeverityLevel,
    ReportType
)
from qm_app.services.visual_diff.image_analyzer.image_processor_helper import (
    aggregate_image_results,
    calculate_group_statistics
)


class TestAggregateImageResults:
    """Unit tests for aggregate_image_results() function"""

    def test_empty_results(self):
        """Test aggregation with empty results list"""
        start_time = time.time()
        aggregation = aggregate_image_results([], "TEST-001", start_time)

        assert aggregation['valid_results'] == []
        assert aggregation['all_differences'] == []
        assert aggregation['total_differences'] == 0
        assert aggregation['overall_severity'] == SeverityLevel.LOW
        assert aggregation['test_likely_passed'] is True
        assert aggregation['needs_human_review'] is False
        assert aggregation['error_message'] is None
        assert 'Processed 0 images' in aggregation['aggregated_raw_response']

    def test_single_successful_result(self):
        """Test aggregation with single successful image result"""
        start_time = time.time()

        # Create mock image model
        image_model = ImageModel(
            screenshot_name="test_panel.png",
            baseline_image_element="data:image/png;base64,baseline",
            current_image_element="data:image/png;base64,current",
            mismatch_image_element="data:image/png;base64,mismatch"
        )

        # Create difference
        diff = DifferenceDetail(
            category=DifferenceCategory.LAYOUT_SHIFT,
            confidence=0.9,
            location_description="Button moved 10px",
            screenshot_name="test_panel.png",
            summary="Layout shift detected"
        )

        # Create result
        result = ImageAnalysisResult(
            image_model=image_model,
            differences=[diff],
            total_differences=1,
            severity=SeverityLevel.MEDIUM,
            test_likely_passed=False,
            needs_human_review=True,
            vision_model="qwen/qwen3-vl-8b-instruct",
            vision_analysis_time=1500,
            raw_response='{"differences": [...]}'
        )

        aggregation = aggregate_image_results([result], "TEST-001", start_time)

        assert len(aggregation['valid_results']) == 1
        assert len(aggregation['all_differences']) == 1
        assert aggregation['total_differences'] == 1
        assert aggregation['overall_severity'] == SeverityLevel.MEDIUM
        assert aggregation['test_likely_passed'] is False
        assert aggregation['needs_human_review'] is True
        assert aggregation['error_message'] is None
        assert 'test_panel.png' in aggregation['aggregated_raw_response']

    def test_multiple_results_with_high_severity(self):
        """Test aggregation with multiple results including HIGH severity"""
        start_time = time.time()

        # Create multiple results with different severities
        results = []
        for i in range(3):
            image_model = ImageModel(
                screenshot_name=f"panel_{i}.png",
                mismatch_image_element=f"data:image/png;base64,mismatch{i}"
            )

            severity = SeverityLevel.HIGH if i == 0 else (
                SeverityLevel.MEDIUM if i == 1 else SeverityLevel.LOW
            )

            result = ImageAnalysisResult(
                image_model=image_model,
                differences=[],
                total_differences=i,
                severity=severity,
                test_likely_passed=(i == 2),
                needs_human_review=(i != 2),
                vision_model="qwen/qwen3-vl-8b-instruct",
                vision_analysis_time=1000 + i * 100,
                raw_response=f'result_{i}'
            )
            results.append(result)

        aggregation = aggregate_image_results(results, "TEST-002", start_time)

        assert len(aggregation['valid_results']) == 3
        assert aggregation['total_differences'] == 3  # 0 + 1 + 2
        assert aggregation['overall_severity'] == SeverityLevel.HIGH  # Has HIGH severity
        assert aggregation['test_likely_passed'] is False  # Not all passed
        assert aggregation['needs_human_review'] is True  # At least one needs review
        assert aggregation['error_message'] is None

    def test_results_with_exceptions(self):
        """Test aggregation with mixed results and exceptions"""
        start_time = time.time()

        # Create valid result
        image_model = ImageModel(
            screenshot_name="valid_panel.png",
            mismatch_image_element="data:image/png;base64,mismatch"
        )
        valid_result = ImageAnalysisResult(
            image_model=image_model,
            differences=[],
            total_differences=0,
            severity=SeverityLevel.LOW,
            test_likely_passed=True,
            needs_human_review=False,
            vision_model="qwen/qwen3-vl-8b-instruct",
            vision_analysis_time=1000,
            raw_response='valid'
        )

        # Create exception
        exception = RuntimeError("API timeout")

        aggregation = aggregate_image_results(
            [valid_result, exception],
            "TEST-003",
            start_time
        )

        assert len(aggregation['valid_results']) == 1  # Only valid result
        assert aggregation['total_differences'] == 0
        assert aggregation['overall_severity'] == SeverityLevel.LOW
        assert aggregation['test_likely_passed'] is True
        assert aggregation['error_message'] is None

    def test_results_with_errors(self):
        """Test aggregation with error messages in results"""
        start_time = time.time()

        # Create result with error
        image_model = ImageModel(
            screenshot_name="failed_panel.png",
            mismatch_image_element="data:image/png;base64,mismatch"
        )
        error_result = ImageAnalysisResult(
            image_model=image_model,
            differences=[],
            total_differences=0,
            severity=SeverityLevel.HIGH,
            test_likely_passed=None,
            vision_model="qwen/qwen3-vl-8b-instruct",
            vision_analysis_time=500,
            raw_response='error',
            error_message="Failed to analyze image"
        )

        aggregation = aggregate_image_results([error_result], "TEST-004", start_time)

        assert len(aggregation['valid_results']) == 1
        assert aggregation['total_differences'] == 0  # Errors don't count
        assert aggregation['overall_severity'] == SeverityLevel.HIGH
        assert aggregation['error_message'] is not None
        assert 'failed_panel.png' in aggregation['error_message']

    def test_all_images_passed(self):
        """Test aggregation when all images passed"""
        start_time = time.time()

        results = []
        for i in range(3):
            image_model = ImageModel(
                screenshot_name=f"panel_{i}.png",
                mismatch_image_element=f"data:image/png;base64,mismatch{i}"
            )

            result = ImageAnalysisResult(
                image_model=image_model,
                differences=[],
                total_differences=0,
                severity=SeverityLevel.LOW,
                test_likely_passed=True,
                needs_human_review=False,
                vision_model="qwen/qwen3-vl-8b-instruct",
                vision_analysis_time=1000,
                raw_response=f'result_{i}'
            )
            results.append(result)

        aggregation = aggregate_image_results(results, "TEST-005", start_time)

        assert aggregation['overall_severity'] == SeverityLevel.LOW
        assert aggregation['test_likely_passed'] is True
        assert aggregation['needs_human_review'] is False


class TestCalculateGroupStatistics:
    """Unit tests for calculate_group_statistics() function"""

    def test_empty_group(self):
        """Test statistics calculation with empty group"""
        test_group = TestGroup(
            group_name="Empty Group",
            group_url="http://example.com/group",
            test_cases=[]
        )

        stats = calculate_group_statistics([], test_group)

        assert stats['total_tests'] == 0
        assert stats['total_differences'] == 0
        assert stats['tests_with_issues'] == 0
        assert stats['tests_passed'] == 0
        assert stats['overall_severity'] == SeverityLevel.LOW

    def test_single_test_passed(self):
        """Test statistics with single passing test"""
        # Create test case
        test_case = TestCase(
            test_id="TEST-001",
            scenario="Login Test",
            test_url="http://example.com",
            match_result="PASS",
            compare_result="PASS",
            report_type=ReportType.EXTENT_REPORT
        )

        # Create analysis result
        analysis_result = AnalysisResult(
            test_case=test_case,
            image_results=[],
            differences=[],
            total_differences=0,
            severity=SeverityLevel.LOW,
            test_likely_passed=True,
            needs_human_review=False,
            vision_model="qwen/qwen3-vl-8b-instruct",
            vision_analysis_time=1000,
            raw_response="passed"
        )

        test_group = TestGroup(
            group_name="Login Tests",
            group_url="http://example.com/login-group",
            test_cases=[test_case]
        )

        stats = calculate_group_statistics([analysis_result], test_group)

        assert stats['total_tests'] == 1
        assert stats['total_differences'] == 0
        assert stats['tests_with_issues'] == 0
        assert stats['tests_passed'] == 1
        assert stats['overall_severity'] == SeverityLevel.LOW

    def test_multiple_tests_mixed_results(self):
        """Test statistics with multiple tests having mixed results"""
        test_cases = []
        analysis_results = []

        # Create 10 tests with different severities
        severity_distribution = [
            SeverityLevel.HIGH,  # 1
            SeverityLevel.HIGH,  # 2
            SeverityLevel.HIGH,  # 3
            SeverityLevel.HIGH,  # 4 (40% HIGH - should trigger HIGH overall)
            SeverityLevel.MEDIUM,
            SeverityLevel.MEDIUM,
            SeverityLevel.LOW,
            SeverityLevel.LOW,
            SeverityLevel.LOW,
            SeverityLevel.LOW
        ]

        for i, severity in enumerate(severity_distribution):
            test_case = TestCase(
                test_id=f"TEST-{i:03d}",
                scenario=f"Test {i}",
                test_url="http://example.com",
                match_result="FAIL" if severity != SeverityLevel.LOW else "PASS",
                compare_result="FAIL" if severity != SeverityLevel.LOW else "PASS",
                report_type=ReportType.EXTENT_REPORT
            )
            test_cases.append(test_case)

            analysis_result = AnalysisResult(
                test_case=test_case,
                image_results=[],
                differences=[],
                total_differences=5 if severity == SeverityLevel.HIGH else (
                    3 if severity == SeverityLevel.MEDIUM else 0
                ),
                severity=severity,
                test_likely_passed=(severity == SeverityLevel.LOW),
                needs_human_review=(severity != SeverityLevel.LOW),
                vision_model="qwen/qwen3-vl-8b-instruct",
                vision_analysis_time=1000,
                raw_response=f"result_{i}"
            )
            analysis_results.append(analysis_result)

        test_group = TestGroup(
            group_name="Mixed Tests",
            group_url="http://example.com/mixed-group",
            test_cases=test_cases
        )

        stats = calculate_group_statistics(analysis_results, test_group)

        assert stats['total_tests'] == 10
        assert stats['total_differences'] == 4 * 5 + 2 * 3  # 20 + 6 = 26
        assert stats['tests_with_issues'] == 6  # 4 HIGH + 2 MEDIUM
        assert stats['tests_passed'] == 4  # 4 LOW
        assert stats['overall_severity'] == SeverityLevel.HIGH  # 40% HIGH

    def test_threshold_30_percent_high(self):
        """Test 30% threshold for HIGH severity"""
        test_cases = []
        analysis_results = []

        # Create 10 tests: 3 HIGH (30%), 7 LOW
        for i in range(10):
            severity = SeverityLevel.HIGH if i < 3 else SeverityLevel.LOW

            test_case = TestCase(
                test_id=f"TEST-{i:03d}",
                scenario=f"Test {i}",
                test_url="http://example.com",
                match_result="FAIL" if severity == SeverityLevel.HIGH else "PASS",
                compare_result="FAIL" if severity == SeverityLevel.HIGH else "PASS",
                report_type=ReportType.EXTENT_REPORT
            )
            test_cases.append(test_case)

            analysis_result = AnalysisResult(
                test_case=test_case,
                image_results=[],
                differences=[],
                total_differences=5 if severity == SeverityLevel.HIGH else 0,
                severity=severity,
                test_likely_passed=(severity == SeverityLevel.LOW),
                needs_human_review=(severity == SeverityLevel.HIGH),
                vision_model="qwen/qwen3-vl-8b-instruct",
                vision_analysis_time=1000,
                raw_response=f"result_{i}"
            )
            analysis_results.append(analysis_result)

        test_group = TestGroup(
            group_name="Threshold Tests",
            group_url="http://example.com/threshold-30",
            test_cases=test_cases
        )

        stats = calculate_group_statistics(analysis_results, test_group)

        # 30% HIGH should NOT trigger HIGH overall (needs > 30%)
        assert stats['overall_severity'] == SeverityLevel.MEDIUM

    def test_threshold_31_percent_high(self):
        """Test just above 30% threshold for HIGH severity"""
        test_cases = []
        analysis_results = []

        # Create 10 tests: 4 HIGH (40%), 6 LOW
        for i in range(10):
            severity = SeverityLevel.HIGH if i < 4 else SeverityLevel.LOW

            test_case = TestCase(
                test_id=f"TEST-{i:03d}",
                scenario=f"Test {i}",
                test_url="http://example.com",
                match_result="FAIL" if severity == SeverityLevel.HIGH else "PASS",
                compare_result="FAIL" if severity == SeverityLevel.HIGH else "PASS",
                report_type=ReportType.EXTENT_REPORT
            )
            test_cases.append(test_case)

            analysis_result = AnalysisResult(
                test_case=test_case,
                image_results=[],
                differences=[],
                total_differences=5 if severity == SeverityLevel.HIGH else 0,
                severity=severity,
                test_likely_passed=(severity == SeverityLevel.LOW),
                needs_human_review=(severity == SeverityLevel.HIGH),
                vision_model="qwen/qwen3-vl-8b-instruct",
                vision_analysis_time=1000,
                raw_response=f"result_{i}"
            )
            analysis_results.append(analysis_result)

        test_group = TestGroup(
            group_name="Threshold Tests",
            group_url="http://example.com/threshold-40",
            test_cases=test_cases
        )

        stats = calculate_group_statistics(analysis_results, test_group)

        # > 30% HIGH should trigger HIGH overall
        assert stats['overall_severity'] == SeverityLevel.HIGH

    def test_medium_severity_logic(self):
        """Test MEDIUM severity calculation logic"""
        test_cases = []
        analysis_results = []

        # Create 10 tests: 4 MEDIUM (40%), 6 LOW
        for i in range(10):
            severity = SeverityLevel.MEDIUM if i < 4 else SeverityLevel.LOW

            test_case = TestCase(
                test_id=f"TEST-{i:03d}",
                scenario=f"Test {i}",
                test_url="http://example.com",
                match_result="FAIL" if severity == SeverityLevel.MEDIUM else "PASS",
                compare_result="FAIL" if severity == SeverityLevel.MEDIUM else "PASS",
                report_type=ReportType.EXTENT_REPORT
            )
            test_cases.append(test_case)

            analysis_result = AnalysisResult(
                test_case=test_case,
                image_results=[],
                differences=[],
                total_differences=3 if severity == SeverityLevel.MEDIUM else 0,
                severity=severity,
                test_likely_passed=(severity == SeverityLevel.LOW),
                needs_human_review=(severity == SeverityLevel.MEDIUM),
                vision_model="qwen/qwen3-vl-8b-instruct",
                vision_analysis_time=1000,
                raw_response=f"result_{i}"
            )
            analysis_results.append(analysis_result)

        test_group = TestGroup(
            group_name="Medium Tests",
            group_url="http://example.com/medium-group",
            test_cases=test_cases
        )

        stats = calculate_group_statistics(analysis_results, test_group)

        # > 30% MEDIUM should trigger MEDIUM overall
        assert stats['overall_severity'] == SeverityLevel.MEDIUM
