"""
Customer Defect Processing Service.

Main orchestration service for customer defect workflow automation.
Coordinates identification, tracking, owner assignment, and reporting of customer defects.

Usage:
    config = CustomerDefectConfig.from_default()
    processing_service = CustomerDefectProcessingService(config)
    # Process all categories
    result = await processing_service.process_all_categories_async()
    # Process specific category
    result = await processing_service.identify_defects_by_category_async(
        DefectCategory.UNSCHEDULED
    )
    # Generate report
    report = await processing_service.generate_processing_report_async(
        job_id="job_123",
        batch_result=result
    )
"""

import asyncio
import uuid
from pathlib import Path
from datetime import datetime
from typing import List
import time
import sys

sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
from qm_app.services.jira_service.customer_defect_service.customer_defect_config import CustomerDefectConfig
from qm_app.services.jira_service.customer_defect_service.customer_defect_search_service import CustomerDefectSearchService
from qm_app.services.jira_service.customer_defect_service.defect_owner_assignment_service import DefectOwnerAssignmentService
from qm_app.services.jira_service.customer_defect_service.customer_defect_generate_report import CustomerDefectReportGenerationService
from qm_app.services.jira_service.customer_defect_service.customer_defect_db_service import CustomerDefectDBService
from qm_app.services.jira_service.customer_defect_service.customer_defect_processing_models import (
    DefectCategory,
    DefectProcessingResult,
    BatchProcessingResult,
    ProcessingReport
)
from qm_app.services.jira_service.models.jira_issue_model import JiraIssue
from qm_app.utils.logger import app_logger as logger


class CustomerDefectProcessingService:
    """
    Main service for customer defect workflow automation.
    Orchestrates identification, tracking, and reporting of customer defects.
    """

    def __init__(self, config: CustomerDefectConfig = None):
        """
        Initialize the processing service.

        Args:
            config: CustomerDefectConfig instance (loads default if None)
        """
        if config is None:
            config = CustomerDefectConfig.from_default()

        self.config = config
        self.search_service = CustomerDefectSearchService(config)
        self.assignment_service = DefectOwnerAssignmentService(config)
        self.report_service = CustomerDefectReportGenerationService()
        self.db_service = CustomerDefectDBService()
        self.logger = logger

    async def identify_defects_by_category_async(
        self,
        category: DefectCategory,
        assign_owners: bool = True,
        use_cache: bool = True,
        progress_callback: callable = None,
        job_id: str = None,
        save_to_db: bool = True
    ) -> DefectProcessingResult:
        """
        Identify defects for a specific category and optionally assign owners.

        Args:
            category: The defect category to process
            assign_owners: Whether to auto-assign owners using LLM
            use_cache: Whether to use cached results
            progress_callback: Optional callback function(status, progress, message) for tracking progress
            job_id: Job ID for database tracking (generated if None)
            save_to_db: Whether to save results to database (default: True)

        Returns:
            DefectProcessingResult with defects and assignment status
        """
        start_time = time.time()
        result = DefectProcessingResult(category=category)

        # Generate job_id if not provided
        if job_id is None:
            import uuid
            job_id = str(uuid.uuid4())[:8]

        try:
            self.logger.info(f"Processing category: {category.value} with job_id: {job_id}")
            if progress_callback:
                progress_callback('running', 10, f'Processing category: {category.value}')

            # Step 1: Search for defects based on category
            if progress_callback:
                progress_callback('running', 20, f'Searching for {category.value} defects...')

            defects = await self._search_by_category(category)

            result.total_count = len(defects)
            self.logger.info(f"Found {result.total_count} defects for category {category.value}")

            if progress_callback:
                progress_callback('running', 40, f'Found {result.total_count} defects for {category.value}')

            if result.total_count == 0:
                result.warnings.append(f"No defects found for category {category.value}")
                return result

            # Step 2: Assign owners if requested
            if assign_owners:
                try:
                    if progress_callback:
                        progress_callback('running', 50, f'Assigning owners for {category.value}...')

                    assigned_defects = await self.assignment_service.batch_assign_owners_async(
                        jira_issues=defects,
                        use_cache=use_cache,
                        batch_size=self.config.batch_size,
                        save_to_db=save_to_db,
                        job_id=job_id,
                        category=category.value
                    )

                    # Count assignments
                    for defect in assigned_defects:
                        if defect.proposed_owner:
                            result.assigned_count += 1
                        else:
                            result.unassigned_count += 1

                    result.defects = assigned_defects
                    self.logger.info(
                        f"Assigned owners: {result.assigned_count}/{result.total_count} "
                        f"for category {category.value}"
                    )

                    if progress_callback:
                        progress_callback('running', 70, f'Assigned {result.assigned_count}/{result.total_count} owners for {category.value}')

                except Exception as e:
                    error_msg = f"Owner assignment failed for {category.value}: {str(e)}"
                    self.logger.error(error_msg)
                    result.errors.append(error_msg)
                    result.defects = defects
                    result.unassigned_count = result.total_count
            else:
                result.defects = defects
                result.unassigned_count = result.total_count

        except Exception as e:
            error_msg = f"Failed to process category {category.value}: {str(e)}"
            self.logger.error(error_msg)
            result.errors.append(error_msg)

        finally:
            result.processing_time_seconds = time.time() - start_time
            self.logger.info(
                f"Category {category.value} processing completed in "
                f"{result.processing_time_seconds:.2f}s"
            )

        return result

    async def _search_by_category(
        self,
        category: DefectCategory,
    ) -> List[JiraIssue]:
        """
        Search for defects based on category type.

        Args:
            category: The defect category to search
            use_cache: Whether to use cached results

        Returns:
            List of JiraIssue objects
        """
        if category == DefectCategory.UNSCHEDULED:
            return await self.search_service.search_unscheduled_defects_async()

        elif category == DefectCategory.URGENT_RESEARCH:
            return await self.search_service.search_urgent_research_defects_async(
                no_update_days=self.config.urgent_research_no_update_days
            )

        elif category == DefectCategory.FUTURE_RELEASE:
            return await self.search_service.search_future_release_defects_async(
                release_versions=self.config.future_release_versions
            )

        elif category == DefectCategory.REQUIRES_RCA:
            return await self.search_service.search_defects_requiring_rca_async(
                tracking_start_date=self.config.rca_tracking_start_date,
                lookback_months=self.config.rca_lookback_months,
                timezone=self.config.timezone
            )

        else:
            raise ValueError(f"Unknown category: {category}")

    async def process_all_categories_async(
        self,
        categories: List[DefectCategory] = None,
        assign_owners: bool = True,
        use_cache: bool = True,
        progress_callback: callable = None,
        job_id: str = None,
        save_to_db: bool = True
    ) -> BatchProcessingResult:
        """
        Process all defect categories in a single run.

        Args:
            categories: List of categories to process (None = all categories)
            assign_owners: Whether to auto-assign owners using LLM
            use_cache: Whether to use cached results
            progress_callback: Optional callback function(status, progress, message) for tracking progress
            job_id: Job ID for database tracking (generated if None)
            save_to_db: Whether to save results to database (default: True)

        Returns:
            BatchProcessingResult with results for all categories
        """
        batch_result = BatchProcessingResult(
            start_time=datetime.now().isoformat()
        )

        # Generate job_id if not provided
        if job_id is None:
            import uuid
            job_id = str(uuid.uuid4())[:8]

        # Use all categories if not specified
        if categories is None:
            categories = list(DefectCategory)

        # Create job status in database if save_to_db is True
        if save_to_db:
            try:
                category_names = ",".join([cat.value for cat in categories])
                await self.db_service.create_job_status_async(
                    job_id=job_id,
                    category=category_names,
                    status="running"
                )
                self.logger.info(f"Created job status in database for job_id={job_id}")
            except Exception as e:
                error_msg = f"Failed to create job status: {str(e)}"
                self.logger.error(error_msg)
                batch_result.errors.append(error_msg)

        try:
            self.logger.info(f"Starting batch processing for {len(categories)} categories with job_id: {job_id}")
            if progress_callback:
                progress_callback('running', 5, f'Starting batch processing for {len(categories)} categories...')

            # Process each category sequentially (to avoid overwhelming the API)
            for idx, category in enumerate(categories):
                # Calculate progress for this category (5% start + 70% for processing categories)
                base_progress = 5 + int((idx / len(categories)) * 70)

                # Create a wrapper callback for this specific category
                def category_callback(status, progress, message):
                    # Map category progress (0-100) to overall progress range for this category
                    category_range = 70 / len(categories)
                    adjusted_progress = base_progress + int((progress / 100) * category_range)
                    if progress_callback:
                        progress_callback(status, adjusted_progress, message)

                try:
                    result = await self.identify_defects_by_category_async(
                        category=category,
                        assign_owners=assign_owners,
                        use_cache=use_cache,
                        progress_callback=category_callback if progress_callback else None,
                        job_id=job_id,
                        save_to_db=save_to_db
                    )
                    batch_result.add_category_result(result)

                except Exception as e:
                    error_msg = f"Failed to process category {category.value}: {str(e)}"
                    self.logger.error(error_msg)
                    batch_result.errors.append(error_msg)

        except Exception as e:
            error_msg = f"Batch processing failed: {str(e)}"
            self.logger.error(error_msg)
            batch_result.errors.append(error_msg)

        finally:
            batch_result.end_time = datetime.now().isoformat()
            self.logger.info(f"Batch processing completed: {batch_result.get_summary()}")

            # Update job status in database if save_to_db is True
            if save_to_db:
                try:
                    # Calculate totals
                    total_defects = sum(
                        result.total_count
                        for result in batch_result.results_by_category.values()
                    )
                    processed_defects = sum(
                        result.assigned_count + result.unassigned_count
                        for result in batch_result.results_by_category.values()
                    )

                    # Determine final status
                    final_status = "completed" if not batch_result.errors else "failed"
                    error_message = "; ".join(batch_result.errors) if batch_result.errors else None

                    await self.db_service.update_job_status_async(
                        job_id=job_id,
                        status=final_status,
                        total_defects=total_defects,
                        processed_defects=processed_defects,
                        error_message=error_message
                    )
                    self.logger.info(
                        f"Updated job status in database for job_id={job_id}: "
                        f"status={final_status}, total={total_defects}, processed={processed_defects}"
                    )
                except Exception as e:
                    error_msg = f"Failed to update job status: {str(e)}"
                    self.logger.error(error_msg)

        return batch_result

    async def generate_processing_report_async(
        self,
        job_id: str,
        batch_result: BatchProcessingResult,
        output_dir: str = None,
        generate_excel: bool = True,
        generate_json: bool = True,
        category: str = "all",
        progress_callback: callable = None,
        save_to_file: bool = False
    ) -> ProcessingReport:
        """
        Generate comprehensive report for a processing job.

        Args:
            job_id: Unique job identifier
            batch_result: Batch processing result to report on
            output_dir: Directory to save reports (uses config default if None)
            generate_excel: Whether to generate Excel report
            generate_json: Whether to generate JSON report
            category: Category name for report filename (default: "all")
            progress_callback: Optional callback function(status, progress, message) for tracking progress
            save_to_file: Whether to save reports to files (default: False)

        Returns:
            ProcessingReport with file paths (empty if save_to_file=False)
        """
        # Delegate to the report generation service
        return await self.report_service.generate_processing_report_async(
            job_id=job_id,
            batch_result=batch_result,
            output_dir=output_dir,
            generate_excel=generate_excel,
            generate_json=generate_json,
            category=category,
            progress_callback=progress_callback,
            save_to_file=save_to_file
        )

    async def get_defect_details_async(
        self,
        issue_keys: List[str],
        include_comments: bool = False
    ) -> List[JiraIssue]:
        """
        Get detailed information for specific defects.

        Args:
            issue_keys: List of issue keys to fetch
            include_comments: Whether to include comments

        Returns:
            List of JiraIssue objects with detailed information
        """
        try:
            # Use the JiraService from search_service to fetch details
            from qm_app.services.jira_service.jira_service import JiraService
            jira_service = JiraService()

            defects = await jira_service.batch_get_data_async(
                issue_keys=issue_keys
            )

            self.logger.info(f"Fetched details for {len(defects)} defects")
            return defects

        except Exception as e:
            error_msg = f"Failed to fetch defect details: {str(e)}"
            self.logger.error(error_msg)
            raise


# Example usage
async def main():
    """Example usage of CustomerDefectProcessingService."""

    # Initialize service
    processing_service = CustomerDefectProcessingService()

    # Process all categories (saves to DB by default)
    print("Processing all categories...")
    job_id = str(uuid.uuid4())[:8]
    batch_result = await processing_service.process_all_categories_async(
        categories=[DefectCategory.UNSCHEDULED],
        assign_owners=True,
        use_cache=True,
        job_id=job_id,
        save_to_db=True  # Save to database (default: True)
    )

    print("\nBatch Processing Summary:")
    print(batch_result.get_summary())
    print(f"\nCategories processed: {batch_result.categories_processed}")
    print(f"Job ID: {job_id}")

    for category, result in batch_result.results_by_category.items():
        print(f"\n{category.value}:")
        print(f"  Total: {result.total_count}")
        print(f"  Assigned: {result.assigned_count}")
        print(f"  Unassigned: {result.unassigned_count}")

    # Generate report (optional, only if save_to_file=True)
    print("\nGenerating report files...")
    report = await processing_service.generate_processing_report_async(
        job_id=job_id,
        batch_result=batch_result,
        category="all",
        generate_excel=True,
        generate_json=True,
        save_to_file=True  # Set to True to generate files (default: False)
    )

    if report.excel_file_path:
        print("\nReport files generated:")
        print(f"  Excel: {report.excel_file_path}")
        print(f"  JSON: {report.json_file_path}")
    else:
        print("\nNo report files generated (data saved to database only)")


if __name__ == "__main__":
    asyncio.run(main())
