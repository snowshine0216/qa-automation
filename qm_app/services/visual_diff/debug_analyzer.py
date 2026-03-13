"""
Debug Mode Analyzer

Provides visual diff analysis with manually uploaded images,
bypassing Jenkins scraping entirely.
"""

import time
from typing import Optional, Dict

from qm_app.services.visual_diff.data_model import (
    DebugAnalysisRequest,
    ImageModel,
    TestCase,
    TestGroup,
    GroupAnalysisResult,
    ReportType,
)
from qm_app.services.visual_diff.image_analyzer.image_processor import ImageProcessor
from qm_app.services.visual_diff.report_generator.report_generator import ReportGeneratorService
from qm_app.services.storage import get_debug_image_storage
from qm_app.utils.logger import app_logger as logger


class DebugModeAnalyzer:
    """
    Analyzer for debug mode - manual image upload without Jenkins.

    Key Differences from VisualDiffAnalyzer:
    - No Jenkins URL required
    - No web scraping step
    - Accepts pre-uploaded images via object keys
    - Provides detailed cost tracking

    Usage:
        analyzer = DebugModeAnalyzer(debug_request=debug_request)
        result = await analyzer.analyze()
    """

    def __init__(
        self,
        debug_request: DebugAnalysisRequest,
        celery_task: Optional[any] = None,
        task_id: Optional[str] = None,
    ):
        """
        Initialize Debug Mode Analyzer.

        Args:
            debug_request: DebugAnalysisRequest with image URLs, feature context, and vision_model
            celery_task: Optional Celery task for progress updates
            task_id: Optional task ID for tracking
        """
        self.debug_request = debug_request
        self.vision_model = debug_request.vision_model  # Use vision_model from request
        self.celery_task = celery_task
        self.task_id = task_id or str(__import__('uuid').uuid4())

        # Cost tracking (uses OpenRouterUsageMetrics from be-cost-track.md)
        self.usage_metrics = None  # Will be populated from analysis results
        self._start_time = None
        self._image_load_time_ms = 0
        self._report_generation_time_ms = 0

        # Components
        self.storage_service = get_debug_image_storage()
        self.report_generator = ReportGeneratorService()

        logger.info(
            f"DebugModeAnalyzer initialized - "
            f"task_id={self.task_id}, "
            f"vision_model={self.vision_model}"
        )

    def _update_progress(self, message: str, progress: int, state: str = 'PROGRESS'):
        """Update Celery task progress."""
        logger.info(f"[{self.task_id}] {message} ({progress}%)")
        if self.celery_task:
            self.celery_task.update_state(
                state=state,
                meta={'progress': progress, 'message': message}
            )

    async def analyze(self) -> Dict:
        """
        Execute debug mode analysis workflow.

        Workflow:
        1. Load images from MinIO (0-20%)
        2. Build synthetic test case (20-30%)
        3. Run vision analysis (30-80%)
        4. Generate report and save (80-100%)

        Returns:
            Dict with analysis results and usage_metrics (OpenRouterUsageMetrics)
        """
        self._start_time = time.time()

        try:
            # Step 1: Load images from MinIO
            self._update_progress("Loading images from storage...", 10)
            image_load_start = time.time()

            # Process image URLs to get data URIs
            image_data = await self.debug_request.process_image_urls()

            self._image_load_time_ms = int((time.time() - image_load_start) * 1000)

            # Step 2: Build synthetic test case
            self._update_progress("Preparing analysis...", 25)
            test_case, image_model = self._build_test_case(image_data)
            test_group = self._build_test_group(test_case)

            # Step 3: Run vision analysis
            self._update_progress("Analyzing with AI...", 35)

            processor = ImageProcessor(
                vision_model=self.vision_model,
                cache_enabled=False,  # No caching for debug mode
                analysis_mode='debug',
                feature_context=self.debug_request.feature_context
            )

            # Process with token tracking (usage_metrics populated by ImageProcessor)
            analysis_result = await processor.process_test_case(
                test_case=test_case,
                cache_enabled=False
            )

            # Extract usage_metrics from analysis_result
            # This calls get_aggregated_usage_metrics() which:
            # 1. Aggregates metrics from all image_results
            # 2. Updates analysis_result.usage_metrics internally
            # 3. Returns the aggregated dict for storage
            analysis_result.get_aggregated_usage_metrics()

            # Step 4: Generate report
            self._update_progress("Generating report...", 80)
            report_start = time.time()

            group_result = GroupAnalysisResult(
                test_group=test_group,
                analysis_results=[analysis_result],
                total_tests=1,
                total_differences=analysis_result.total_differences,
                tests_with_issues=1 if analysis_result.total_differences > 0 else 0,
                tests_passed=0 if analysis_result.total_differences > 0 else 1,
            )

            summary_report = await self.report_generator.generate_grouped_statistics(
                group_analysis_results=[group_result],
                report_url=f"debug://{self.task_id}"
            )

            self._report_generation_time_ms = int((time.time() - report_start) * 1000)

            # Step 5: Save to database
            self._update_progress("Saving report...", 90)

            from qm_app.services.visual_diff.db_utils import (
                save_analysis_report_to_db,
                batch_save_analysis_results
            )

            report_id = save_analysis_report_to_db(
                jenkins_url=f"debug://{self.task_id}",
                statistics=summary_report,
                vision_model=self.vision_model,
                analysis_mode='debug',
                feature_context=self.debug_request.feature_context.to_db_dict() if self.debug_request.feature_context else None,
            )

            if report_id:
                batch_save_analysis_results(
                    [analysis_result],
                    report_id,
                    analysis_mode='debug'
                )

            # Finalize timing metrics
            total_time_ms = int((time.time() - self._start_time) * 1000)

            self._update_progress("Analysis completed", 100)

            # Build response with usage_metrics
            debug_metrics = {
                'total_time_ms': total_time_ms,
                'image_load_time_ms': self._image_load_time_ms,
                'report_generation_time_ms': self._report_generation_time_ms,
            }
            if self.usage_metrics:
                debug_metrics.update(self.usage_metrics)

            return {
                'status': 'success',
                'summary_report': summary_report,
                'analysis_result': analysis_result,
                'report_id': report_id,
                'usage_metrics': self.usage_metrics,
                'debug_metrics': debug_metrics,
            }

        except Exception as e:
            logger.error(f"Debug analysis failed: {e}", exc_info=True)
            self._update_progress(f"Analysis failed: {str(e)}", 0, state='FAILURE')
            raise

        finally:
            await self.report_generator.close()

    def _build_test_case(self, image_data: dict) -> tuple:
        """Build synthetic test case from debug request and processed image data."""
        req = self.debug_request

        # Create ImageModel from processed images
        # Note: Include original URLs for database storage (used by db_utils to save original_urls)
        image_model = ImageModel(
            screenshot_name=req.test_name,
            # Original URLs (for database storage)
            baseline_image_url=req.baseline_image_url,
            current_image_url=req.actual_image_url,
            mismatch_image_url=req.mismatch_image_url,
            # Data URIs (for vision API)
            baseline_data_uri=image_data.get('baseline_data_uri'),
            current_data_uri=image_data.get('actual_data_uri'),
            mismatch_data_uri=image_data.get('mismatch_data_uri'),
            # MinIO keys (for presigned URL generation)
            baseline_minio_key=image_data.get('baseline_minio_key'),
            current_minio_key=image_data.get('actual_minio_key'),
            mismatch_minio_key=image_data.get('mismatch_minio_key'),
        )

        test_case = TestCase(
            test_id=f"debug-{self.task_id}",
            scenario=req.test_name,
            test_url=f"debug://{self.task_id}",
            match_result="Unknown",
            compare_result="Unknown",
            images=[image_model],
            report_type=ReportType.UNKNOWN,
            group_name="Debug Analysis",
        )

        return test_case, image_model

    def _build_test_group(self, test_case: TestCase) -> TestGroup:
        """Build synthetic test group."""
        return TestGroup(
            group_name="Debug Analysis",
            group_url=f"debug://{self.task_id}",
            test_cases=[test_case],
            report_type=ReportType.UNKNOWN,
        )
