"""
Visual Diff Analyzer - Main Entry Point
Main orchestration for the entire visual diff analysis workflow
"""

import asyncio
import sys
from pathlib import Path
from typing import Optional, Dict

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))

import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from qm_app.services.visual_diff.page_scraper.web_scraper import VisualDiffWebScraper
from qm_app.services.visual_diff.image_analyzer.image_url_converter import ImageURLConverter
from qm_app.services.visual_diff.image_analyzer.image_processor import ImageProcessor
from qm_app.services.visual_diff.report_generator.report_generator import ReportGeneratorService
from qm_app.services.visual_diff.data_model import JenkinsCredentials, FeatureChangeContext
from qm_app.utils.logger import api_logger as logger


class VisualDiffAnalyzer:
    """
    Main orchestrator for Visual Diff Analysis workflow with Celery integration

    Workflow:
    1. Scrape Jenkins view/job to get failed test reports (0-10%)
    2. Convert image URLs to data URIs (10-55% with granular progress)
    3. AI Analysis - Two-Phase Save Phase 1 (55-80% with granular progress)
    4. Generate Report & Save - Two-Phase Save Phase 2 (80-100%)

    Two-Phase Save Workflow:
    - Phase 1 (Step 3): Process all tests WITHOUT saving to DB
    - Phase 2 (Step 4): Save report summary first, then batch save test analyses
    """

    def __init__(
        self,
        jenkins_url: str,
        credentials: Optional[JenkinsCredentials] = None,
        cache_enabled: bool = True,
        concurrency_limit: int = 10,
        vision_model: str = "qwen/qwen3-vl-8b-instruct",
        task_id: Optional[str] = None,
        celery_task: Optional[any] = None,
        analysis_mode: Optional[str] = None,
        feature_context: Optional[FeatureChangeContext] = None
    ):
        """
        Initialize Visual Diff Analyzer

        Args:
            jenkins_url: Jenkins view or job URL
            credentials: Jenkins authentication credentials
            cache_enabled: Enable database caching for analysis results
            concurrency_limit: Maximum concurrent operations
            vision_model: Vision LLM model to use for analysis
            task_id: Optional task ID for progress tracking (auto-generated if not provided)
            celery_task: Celery task instance for progress updates
            analysis_mode: Analysis mode for visual diff ('standard', 'detailed', etc.)
            feature_context: Feature change context for analysis
        """
        self.jenkins_url = jenkins_url
        self.credentials = credentials
        self.cache_enabled = cache_enabled
        self.concurrency_limit = concurrency_limit
        self.vision_model = vision_model
        self.celery_task = celery_task
        self.analysis_mode = analysis_mode
        self.feature_context = feature_context

        # Generate or use provided task_id for progress tracking
        import uuid
        self.task_id = task_id if task_id else str(uuid.uuid4())

        # Initialize components (scraper will be initialized in __aenter__)
        self.scraper = None  # Will be initialized in async context manager

        self.converter = ImageURLConverter(
            credentials=credentials.__dict__ if credentials else {},
            concurrency_limit=concurrency_limit,
            cache_enabled=cache_enabled
        )

        self.processor = ImageProcessor(
            concurrency_limit=concurrency_limit,
            vision_model=vision_model,
            cache_enabled=cache_enabled,
            analysis_mode=analysis_mode or 'standard',
            feature_context=feature_context
        )

        self.report_generator = ReportGeneratorService()

        logger.info(
            f"VisualDiffAnalyzer initialized - "
            f"cache_enabled={cache_enabled}, "
            f"vision_model={vision_model}, "
            f"task_id={self.task_id}, "
            f"analysis_mode={analysis_mode}, "
            f"feature_context={'provided' if feature_context else 'none'}"
        )

    def _update_celery_progress(self, message: str, progress: int, state: str = 'PROGRESS'):
        """Update Celery task state with progress information"""
        logger.info(f"[{self.task_id}] {message} ({progress}%)")
        if self.celery_task:
            self.celery_task.update_state(
                state=state,
                meta={
                    'progress': progress,
                    'message': message
                }
            )

    async def analyze(
        self,
        max_jobs: Optional[int] = None
    ) -> Dict:
        """
        Execute 4-step analysis workflow with Two-Phase Save

        Steps:
        1. Scrape Jenkins (0-10%)
        2. Convert Images (10-55% with granular progress)
        3. AI Analysis (55-80% with granular progress) - WITHOUT saving to DB
        4. Generate Report - Save report FIRST, then batch save test analyses

        Two-Phase Save Workflow:
        - Phase 1: Process all tests without saving to DB
        - Phase 2: Save report summary, then batch save test analyses with report_id

        Args:
            max_jobs: Maximum number of jobs to process (None = all)

        Returns:
            Dictionary containing summary report, results, and database IDs
        """
        try:
            # Step 1: Scrape Jenkins
            self._update_celery_progress("Scraping Jenkins...", 10)
            test_groups = await self.scraper.scrape_test_report_grouped(
                view_url=self.jenkins_url,
                max_jobs=max_jobs
            )

            total_tests = sum(len(g.test_cases) for g in test_groups)
            logger.info(
                f"Scraped {len(test_groups)} test groups with {total_tests} total tests"
            )

            if not test_groups:
                logger.warning("No test groups found, exiting")
                self._update_celery_progress("No test groups found", 0, state='FAILURE')
                return {
                    'status': 'no_tests_found',
                    'test_groups': 0,
                    'total_tests': 0
                }

            # Step 2: Convert Images (with progress callback)
            self._update_celery_progress("Converting images...", 30)

            # Define progress callback for image conversion
            def conversion_progress_callback(current: int, total: int, group_name: str = ""):
                """Update progress during image conversion"""
                progress = 30 + int((current / total) * 25)  # 30-55% range
                message = f"Converting images... {current}/{total}"
                if group_name:
                    message += f" (Group: {group_name})"
                self._update_celery_progress(message, progress)

            converted_groups = await self.converter.convert_batch_group_images(
                test_groups=test_groups,
                progress_callback=conversion_progress_callback
            )

            # Step 3: AI Analysis (TWO-PHASE SAVE - Phase 1: Don't save to DB yet)
            self._update_celery_progress("Analyzing with AI...", 55)

            # Define progress callback for AI analysis
            def analysis_progress_callback(current: int, total: int, group_result=None):
                """Update progress during AI analysis"""
                progress = 55 + int((current / total) * 25)  # 55-80% range
                message = f"Analyzing with AI... {current}/{total}"
                if group_result:
                    message += f" (Group: {group_result.test_group.group_name})"
                self._update_celery_progress(message, progress)

            # Process WITHOUT saving to DB
            group_analysis_results = await self.processor.process_test_groups(
                test_groups=converted_groups,
                cache_enabled=self.cache_enabled,
                progress_callback=analysis_progress_callback
            )

            # Step 4: Generate Statistics and Save Report (TWO-PHASE SAVE - Phase 2)
            self._update_celery_progress("Generating report...", 80)

            # Generate statistics
            summary_report = await self.report_generator.generate_grouped_statistics(
                group_analysis_results=group_analysis_results,
                report_url=self.jenkins_url
            )

            # Save report summary FIRST to get report_id
            self._update_celery_progress("Saving report...", 85)
            from qm_app.services.visual_diff.db_utils import (
                save_analysis_report_to_db,
                batch_save_analysis_results
            )

            report_id = save_analysis_report_to_db(
                jenkins_url=self.jenkins_url,
                statistics=summary_report,
                vision_model=self.vision_model,
                analysis_mode=self.analysis_mode or 'standard',
                feature_context=self.feature_context.to_db_dict() if self.feature_context else None,
            )

            if not report_id:
                logger.error("Failed to create report summary, cannot save test analyses")
                # Return results even if DB save failed
                return {
                    'status': 'success',
                    'summary_report': summary_report,
                    'group_analysis_results': group_analysis_results,
                    'report_id': None,
                    'warning': 'Report saved in memory only, database persistence failed'
                }

            # NOW batch save all test analyses with report_id
            self._update_celery_progress("Saving test analyses...", 90)

            # Flatten all analysis results from all groups
            all_analysis_results = []
            for group_result in group_analysis_results:
                all_analysis_results.extend(group_result.analysis_results)

            saved_count = batch_save_analysis_results(
                all_analysis_results,
                report_id,
                analysis_mode=self.analysis_mode or 'standard'
            )
            logger.info(f"Saved {saved_count} test analyses to report {report_id}")

            self._update_celery_progress("Analysis completed successfully", 100)

            return {
                'status': 'success',
                'summary_report': summary_report,
                'group_analysis_results': group_analysis_results,
                'report_id': report_id,
                'saved_count': saved_count
            }

        except Exception as e:
            error_msg = f"Analysis failed: {str(e)}"
            logger.error(error_msg, exc_info=True)
            self._update_celery_progress(f"Analysis failed: {str(e)}", 0, state='FAILURE')
            raise

        finally:
            await self.report_generator.close()

    async def __aenter__(self):
        """Async context manager entry - initialize scraper"""
        # Initialize scraper with async context manager
        self.scraper = VisualDiffWebScraper(
            base_url=self.jenkins_url,
            credentials=self.credentials
        )
        # Enter the scraper's context manager to initialize httpx client
        await self.scraper.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.scraper:
            await self.scraper.__aexit__(exc_type, exc_val, exc_tb)
        await self.report_generator.close()


# Example usage
async def main():
    """Example usage of VisualDiffAnalyzer"""

    # Jenkins credentials
    credentials = JenkinsCredentials(
        username="",  # Your Jenkins username
        password=""   # Your Jenkins API token
    )

    # Jenkins view or job URL
    jenkins_url = "http://ci-master.labs.microstrategy.com:8011/job/Library_Dossier_PieRingSort/539/"
    # jenkins_url = "http://ci-master.labs.microstrategy.com:8011/view/SNOW_JOBS/"
    # jenkins_url = "http://ci-master.labs.microstrategy.com:8011/view/SNOW_JOBS/job/Library_Phone_AcceptanceTest/"
    feature_context = FeatureChangeContext(
        change_description=(
            "refer to the attached snapshot, the location shift of "
            "'no results found' label is expected as production change"
        ),
        minio_object_keys=["reference/ref-mj84pqvq51gk4/508c838b_6.png_mismatch.png"],
        reference_image_presigned_urls=[
            "http://10.23.38.9:9000/visual-diff-reference/reference/ref-mj84pqvq51gk4/"
            "508c838b_6.png_mismatch.png?X-Amz-Algorithm=AWS4-HMAC-SHA256&"
            "X-Amz-Credential=minioadmin%2F20251216%2Fus-east-1%2Fs3%2Faws4_request&"
            "X-Amz-Date=20251216T051538Z&X-Amz-Expires=604800&"
            "X-Amz-SignedHeaders=host&X-Amz-Signature="
            "a561b8acc72e5a95c84fdd22155e07a8aad9383fc8e0321efdb47dc9a5b82cb1"
        ],
    )
    feature_context.get_data_uris()

    # Create analyzer
    async with VisualDiffAnalyzer(
        jenkins_url=jenkins_url,
        credentials=credentials,
        cache_enabled=True,  # Enable DB caching
        concurrency_limit=10,
        analysis_mode='standard',
        vision_model="openai/gpt-5.1-codex-mini",
        # feature_context=feature_context
    ) as analyzer:

        # Run analysis
        result = await analyzer.analyze(max_jobs=2)

        print("\n" + "=" * 80)
        print("Analysis Result")
        print("=" * 80)
        print(f"Status: {result['status']}")
        print(f"Report ID: {result.get('report_id')}")
        print(f"Saved Count: {result.get('saved_count', 0)}")
        print("=" * 80)

        # Access summary report
        if 'summary_report' in result:
            summary = result['summary_report']
            print(f"\nFailed Tests: {summary.failed_tests}")
            print(f"Passed Tests: {summary.passed_tests}")
            print(f"Total Differences: {summary.total_differences}")

            if summary.category_counts:
                print("\nTop Categories:")
                for category, count in list(summary.category_counts.items())[:5]:
                    print(f"  - {category}: {count} occurrences")


if __name__ == "__main__":
    asyncio.run(main())
