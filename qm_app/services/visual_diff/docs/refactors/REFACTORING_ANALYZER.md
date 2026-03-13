# Visual Diff Service - Analyzer Updates

**Related**: [Refactoring Design](./REFACTORING_DESIGN.md)

## Overview

This document describes the updates to `VisualDiffAnalyzer` to integrate with Celery for progress tracking. The analyzer retains its existing components (ImageURLConverter and ImageProcessor) rather than migrating to newer services.

## Updated VisualDiffAnalyzer

### File: `qm_app/services/visual_diff/main.py` (UPDATED)

```python
from qm_app.services.visual_diff.image_analyzer.image_url_converter import ImageURLConverter
from qm_app.services.visual_diff.image_analyzer.image_processor import ImageProcessor
from qm_app.services.visual_diff.report_generator.report_generator import ReportGeneratorService

class VisualDiffAnalyzer:
    def __init__(
        self,
        jenkins_url: str,
        credentials: Optional[JenkinsCredentials] = None,
        cache_enabled: bool = True,
        concurrency_limit: int = 10,
        vision_model: str = "qwen/qwen3-vl-8b-instruct",
        task_id: Optional[str] = None,
        celery_task: Optional[any] = None  # NEW: Celery task instance
    ):
        """
        Initialize Visual Diff Analyzer.
        
        Args:
            cache_enabled: Enable database caching for analysis results
            celery_task: Celery task instance for progress updates
        """
        self.jenkins_url = jenkins_url
        self.credentials = credentials
        self.cache_enabled = cache_enabled
        self.concurrency_limit = concurrency_limit
        self.vision_model = vision_model
        self.task_id = task_id or str(uuid.uuid4())
        self.celery_task = celery_task
        
        # Initialize existing components (NOT new services)
        self.converter = ImageURLConverter(
            credentials=credentials.__dict__ if credentials else {},
            concurrency_limit=concurrency_limit,
            cache_enabled=cache_enabled
        )
        
        self.processor = ImageProcessor(
            concurrency_limit=concurrency_limit,
            vision_model=vision_model,
            cache_enabled=cache_enabled
        )
        
        self.report_generator = ReportGeneratorService()
        
        # ... rest of initialization
    
    async def analyze(self, max_jobs: Optional[int] = None) -> Dict:
        """
        Execute 4-step analysis workflow with Two-Phase Save.
        
        Steps:
        1. Scrape Jenkins (existing)
        2. Convert Images (using ImageURLConverter)
        3. AI Analysis (using ImageProcessor) - WITHOUT saving to DB
        4. Generate Report - Save report FIRST, then batch save test analyses
        
        Two-Phase Save Workflow:
        - Phase 1: Process all tests without saving (save_to_db=False)
        - Phase 2: Save report summary, then batch save test analyses with report_id
        """
        try:
            # Step 1: Scrape Jenkins
            self._update_celery_progress("Scraping Jenkins...", 10)
            test_groups = await self.scraper.scrape_test_report_grouped(
                view_url=self.jenkins_url,
                max_jobs=max_jobs
            )
            
            # Step 2: Convert Images
            self._update_celery_progress("Converting images...", 30)
            
            # Define progress callback for image conversion
            def conversion_progress_callback(current: int, total: int):
                """Update progress during image conversion"""
                progress = 30 + int((current / total) * 25)  # 30-55% range
                self._update_celery_progress(
                    f"Converting images... {current}/{total}",
                    progress
                )
            
            converted_groups = await self.converter.convert_batch_group_images(
                test_groups=test_groups,
                progress_callback=conversion_progress_callback
            )
            
            # Step 3: AI Analysis (TWO-PHASE SAVE - Phase 1: Don't save to DB yet)
            self._update_celery_progress("Analyzing with AI...", 55)
            
            # Define progress callback for AI analysis
            def analysis_progress_callback(current: int, total: int):
                """Update progress during AI analysis"""
                progress = 55 + int((current / total) * 25)  # 55-80% range
                self._update_celery_progress(
                    f"Analyzing with AI... {current}/{total}",
                    progress
                )
            
            # Process WITHOUT saving to DB (save_to_db=False)
            group_analysis_results = await self.processor.process_test_groups(
                test_groups=converted_groups,
                cache_enabled=self.cache_enabled,
                save_to_db=False,  # ← KEY: Don't save during processing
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
                vision_model=self.vision_model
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
            
            saved_count = batch_save_analysis_results(all_analysis_results, report_id)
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
            self._update_celery_progress(f"Analysis failed: {str(e)}", 0, state='FAILURE')
            raise
    
    def _update_celery_progress(self, message: str, progress: int, state: str = 'PROGRESS'):
        """Update Celery task state with progress information"""
        if self.celery_task:
            self.celery_task.update_state(
                state=state,
                meta={
                    'progress': progress,
                    'message': message
                }
            )
    
    # Image conversion is handled by existing ImageURLConverter
    # convert_batch_group_images returns list of test groups with converted image URLs
    # - Database caching controlled by cache_enabled flag
    # - Concurrent processing with configurable concurrency limit
    # - Converts Jenkins URLs to data URIs for AI analysis
    # - Returns updated test groups ready for AI processing
    # - Accepts optional progress_callback(current, total) for real-time progress tracking
    # - Progress callback is invoked after each image conversion completes
    
    # AI analysis is handled by existing ImageProcessor
    # process_test_groups handles AI analysis with Two-Phase Save support
    # - Database caching controlled by cache_enabled flag
    # - save_to_db parameter controls immediate DB persistence (default: True)
    # - When save_to_db=False, processes all tests in memory only
    # - Concurrent processing with configurable concurrency limit
    # - Vision API calls with retry logic
    # - Result parsing and classification
    # - Automatically skips cached results when cache_enabled=True
    # - Accepts optional progress_callback(current, total) for real-time progress tracking
    # - Progress callback is invoked after each test group analysis completes
    
    # Report generation is handled by existing ReportGeneratorService
    # Two-Phase Save workflow:
    # 1. generate_grouped_statistics calculates summary statistics
    # 2. save_analysis_report_to_db saves report summary and returns report_id
    # 3. batch_save_analysis_results saves all test analyses with report_id
    # Benefits:
    # - Proper parent-child relationship (all tests linked to report)
    # - Atomic report creation (report + tests saved together)
    # - No orphaned test analyses in database
    # - Better error handling and rollback capability
```

## Key Changes

1. **Celery Progress Tracking**: Direct Celery task state updates via `update_state()`
2. **Removed ProgressReporter**: Simplified progress tracking using Celery's built-in mechanisms
3. **Retained Existing Components**: Continues using ImageURLConverter and ImageProcessor
4. **Cache Control**: Simplified to single `cache_enabled` flag for database caching
5. **Granular Progress Tracking**: Progress callbacks for both image conversion (30-55%) and AI analysis (55-85%) provide real-time updates during processing

## Benefits

- **Simplicity**: Eliminates unnecessary abstraction layer (ProgressReporter)
- **Direct Integration**: Uses Celery's native progress tracking
- **Backward Compatibility**: Retains existing analyzer logic and components
- **Maintainability**: Less code to maintain, clearer flow

## Progress Tracking with Celery

### Overview
Visual diff analysis now uses Celery's native task state management for progress tracking, eliminating the need for a separate ProgressReporter class.

### Implementation

**Celery Task State Updates:**
```python
def _update_celery_progress(self, message: str, progress: int, state: str = 'PROGRESS'):
    """Update Celery task state with progress information"""
    if self.celery_task:
        self.celery_task.update_state(
            state=state,
            meta={
                'progress': progress,
                'message': message
            }
        )
```

**Usage in analyze() method:**
```python
async def analyze(self, max_jobs: Optional[int] = None) -> Dict:
    try:
        # Step 1: Scrape Jenkins
        self._update_celery_progress("Scraping Jenkins...", 10)
        test_groups = await self.scraper.scrape_test_report_grouped(...)
        
        # Step 2: Convert Images
        self._update_celery_progress("Converting images...", 30)
        
        def conversion_progress_callback(current: int, total: int):
            progress = 30 + int((current / total) * 25)  # 30-55% range
            self._update_celery_progress(f"Converting images... {current}/{total}", progress)
        
        converted_groups = await self.converter.convert_batch_group_images(
            test_groups=test_groups,
            progress_callback=conversion_progress_callback
        )
        
        # Step 3: AI Analysis
        self._update_celery_progress("Analyzing with AI...", 55)
        
        def analysis_progress_callback(current: int, total: int):
            progress = 55 + int((current / total) * 30)  # 55-85% range
            self._update_celery_progress(f"Analyzing with AI... {current}/{total}", progress)
        
        group_analysis_results = await self.processor.process_test_groups(
            test_groups=converted_groups,
            progress_callback=analysis_progress_callback
        )
        
        # Step 4: Generate Report
        self._update_celery_progress("Generating report...", 85)
        summary_report = await self.report_generator.summarize_and_classify_grouped_results(...)
        
        self._update_celery_progress("Analysis completed successfully", 100)
        return {...}
        
    except Exception as e:
        self._update_celery_progress(f"Analysis failed: {str(e)}", 0, state='FAILURE')
        raise
```

### Frontend Progress Polling

**JavaScript polling example:**
```javascript
async function pollTaskStatus(taskId) {
    const response = await fetch(`/api/visual-diff/task-status/${taskId}/`);
    const data = await response.json();
    
    if (data.state === 'PROGRESS') {
        updateProgressBar(data.meta.progress);
        updateStatusMessage(data.meta.message);
        setTimeout(() => pollTaskStatus(taskId), 1000);
    } else if (data.state === 'SUCCESS') {
        showResults(data.result);
    } else if (data.state === 'FAILURE') {
        showError(data.meta.message);
    }
}
```

### Benefits

1. **Native Integration**: Uses Celery's built-in state management
2. **Simplified Code**: No separate ProgressReporter class needed
3. **Standard Pattern**: Follows Celery best practices
4. **Reliable Tracking**: Leverages Celery's proven task state system
