"""
Visual Diff Analyzer - Database Utilities
Handle persistence of analysis results to Django models with image references
"""

from typing import Optional, List, Dict
from django.db import transaction

from .data_model import (
    AnalysisResult, GroupedStatistics,
    TestCase, DifferenceDetail, ImageAnalysisResult,
    DifferenceCategory, SeverityLevel, ReportType, ImageModel,
    FeatureChangeContext
)
from qm_app.utils.logger import app_logger as logger


def save_analysis_result_to_db(
    analysis_result: AnalysisResult,
    report_id: Optional[int] = None,
    analysis_mode: str = "standard"
) -> bool:
    """
    Save AnalysisResult to database with image references.

    Args:
        analysis_result: AnalysisResult object to persist
        report_id: Optional parent report ID for linking

    Returns:
        bool: True if saved successfully, False otherwise
    """
    from django.db import connection

    try:
        from qm_app.models.visual_diff_models import (
            VisualDiffTestAnalysis,
            VisualDiffImage,
            VisualDiffAnalysisReport
        )

        test_case = analysis_result.test_case

        # Convert differences to JSON-serializable format
        differences_json = [
            {
                'category': diff.category.value,
                'confidence': diff.confidence,
                'location_description': diff.location_description,
                'screenshot_name': diff.screenshot_name,
                'location_bounds': diff.location_bounds,
                'baseline_value': diff.baseline_value,
                'current_value': diff.current_value,
                'summary': diff.summary,
            }
            for diff in analysis_result.differences
        ]

        # Convert image_results to JSON with MinIO keys
        image_results_json = []
        for img_result in analysis_result.image_results:
            image_model = img_result.image_model

            img_result_dict = {
                'screenshot_name': image_model.screenshot_name,
                'total_differences': img_result.total_differences,
                'severity': img_result.severity.value if img_result.severity else None,
                'test_likely_passed': img_result.test_likely_passed if img_result.test_likely_passed is not None else False,
                'needs_human_review': img_result.needs_human_review,
                'vision_analysis_time': img_result.vision_analysis_time,
                'error_message': img_result.error_message,
                'differences': [
                    {
                        'category': diff.category.value,
                        'confidence': diff.confidence,
                        'location_description': diff.location_description,
                        'screenshot_name': diff.screenshot_name,
                        'location_bounds': diff.location_bounds,
                        'baseline_value': diff.baseline_value,
                        'current_value': diff.current_value,
                        'summary': diff.summary,
                    }
                    for diff in img_result.differences
                ],
                'image_data': {
                    'baseline_minio_key': image_model.baseline_minio_key,
                    'current_minio_key': image_model.current_minio_key,
                    'mismatch_minio_key': image_model.mismatch_minio_key,
                    'original_urls': {
                        'baseline': image_model.baseline_image_url,
                        'current': image_model.current_image_url,
                        'mismatch': image_model.mismatch_image_url,
                    }
                }
            }
            image_results_json.append(img_result_dict)

        # NEW: Extract cost metrics from AnalysisResult
        cost_metrics = None
        if hasattr(analysis_result, 'get_aggregated_usage_metrics'):
            cost_metrics = analysis_result.get_aggregated_usage_metrics()
        elif analysis_result.usage_metrics:
            # Fallback: if usage_metrics is already a dict
            if isinstance(analysis_result.usage_metrics, dict):
                cost_metrics = analysis_result.usage_metrics
            else:
                # It's an OpenRouterUsageMetrics object
                cost_metrics = analysis_result.usage_metrics.to_dict()

        # Get parent report if report_id provided
        parent_report = None
        if report_id:
            try:
                parent_report = VisualDiffAnalysisReport.objects.get(id=report_id)
            except VisualDiffAnalysisReport.DoesNotExist:
                logger.warning(f"Report {report_id} not found, saving without parent")

        with transaction.atomic():
            # Create or update test analysis record
            db_record, created = VisualDiffTestAnalysis.objects.update_or_create(
                test_id=test_case.test_id,
                scenario=test_case.scenario,
                vision_model=analysis_result.vision_model,
                analysis_mode=analysis_mode,
                defaults={
                    'report': parent_report,
                    'test_url': test_case.test_url,
                    'report_type': test_case.report_type.value,
                    'group_name': test_case.group_name,
                    'match_result': test_case.match_result,
                    'compare_result': test_case.compare_result,
                    'total_differences': analysis_result.total_differences,
                    'severity': analysis_result.severity.value if analysis_result.severity else None,
                    'test_likely_passed': analysis_result.test_likely_passed if analysis_result.test_likely_passed is not None else False,
                    'needs_human_review': analysis_result.needs_human_review,
                    'vision_analysis_time': analysis_result.vision_analysis_time,
                    'differences': differences_json,
                    'image_results': image_results_json,
                    'raw_response': analysis_result.raw_response,
                    'cost_metrics': cost_metrics,  # NEW: Save cost metrics
                }
            )

            # Save image references to separate table
            if created or not db_record.images.exists():
                for img_result in analysis_result.image_results:
                    image_model = img_result.image_model
                    VisualDiffImage.objects.create(
                        test_analysis=db_record,
                        screenshot_name=image_model.screenshot_name,
                        baseline_minio_key=image_model.baseline_minio_key,
                        current_minio_key=image_model.current_minio_key,
                        mismatch_minio_key=image_model.mismatch_minio_key,
                        original_urls={
                            'baseline': image_model.baseline_image_url,
                            'current': image_model.current_image_url,
                            'mismatch': image_model.mismatch_image_url,
                        }
                    )

        action = "Created" if created else "Updated"
        logger.info(
            f"{action} DB record for test_id={test_case.test_id}, "
            f"scenario={test_case.scenario}, "
            f"differences={analysis_result.total_differences}, "
            f"images={len(analysis_result.image_results)}"
        )
        return True

    except Exception as e:
        logger.error(f"Failed to save analysis result to database: {e}", exc_info=True)
        return False
    finally:
        try:
            connection.close()
        except Exception as close_error:
            logger.warning(f"Error closing database connection: {close_error}")


def save_analysis_report_to_db(
    jenkins_url: str,
    statistics: GroupedStatistics,
    vision_model: str = "qwen/qwen3-vl-8b-instruct",
    analysis_mode: str = "standard",
    feature_context: Optional[dict] = None,
) -> Optional[int]:
    """
    Save analysis report summary to database with cost metrics.

    Args:
        jenkins_url: Jenkins URL that was analyzed
        statistics: GroupedStatistics from analysis
        vision_model: Vision model used
        analysis_mode: Analysis mode ('standard', 'regression', 'feature_change')
        feature_context: Feature context dict for feature_change mode
            {
                'change_description': str,
                'minio_object_keys': List[str]
            }

    Returns:
        Report ID if saved successfully, None otherwise
    """
    from django.db import connection

    try:
        from qm_app.models.visual_diff_models import VisualDiffAnalysisReport

        report = VisualDiffAnalysisReport.objects.create(
            jenkins_url=jenkins_url,
            vision_model=vision_model,
            total_tests=statistics.total_tests,
            failed_tests=statistics.failed_tests,
            passed_tests=statistics.passed_tests,
            needs_review_tests=statistics.needs_review_tests,
            total_differences=statistics.total_differences,
            total_groups=statistics.total_groups,
            category_counts=statistics.category_counts,
            severity_distribution=statistics.severity_distribution,
            group_stats=statistics.group_stats,
            analysis_mode=analysis_mode,
            feature_context=feature_context,
            cost_metrics=statistics.cost_metrics,
        )

        logger.info(
            f"Created analysis report {report.id} for {jenkins_url}: "
            f"{statistics.total_tests} tests, {statistics.failed_tests} failed, "
            f"mode={analysis_mode}"
        )
        return report.id

    except Exception as e:
        logger.error(f"Failed to save analysis report to database: {e}", exc_info=True)
        return None
    finally:
        try:
            connection.close()
        except Exception as close_error:
            logger.warning(f"Error closing database connection: {close_error}")


def batch_save_analysis_results(
    analysis_results: List[AnalysisResult],
    report_id: int,
    analysis_mode: str = "standard"
) -> int:
    """
    Batch save multiple analysis results with a parent report ID.
    Used in two-phase save workflow to ensure all test analyses have report_id.

    Args:
        analysis_results: List of AnalysisResult objects to save
        report_id: Parent report ID for linking

    Returns:
        Number of successfully saved results
    """
    saved_count = 0
    for result in analysis_results:
        if save_analysis_result_to_db(result, report_id=report_id, analysis_mode=analysis_mode):
            saved_count += 1
        else:
            logger.warning(
                f"Failed to save test_id={result.test_case.test_id}, "
                f"scenario={result.test_case.scenario}"
            )

    logger.info(f"Batch saved {saved_count}/{len(analysis_results)} test analyses")
    return saved_count


def get_analysis_result_from_db(
    test_id: str,
    scenario: str,
    vision_model: str = None,
    analysis_mode: str = None,
) -> Optional[AnalysisResult]:
    """
    Query existing analysis result from database with image data.
    Retrieves both analysis data and associated images from VisualDiffImage table.

    **IMPORTANT**: This function reconstructs ImageModel objects from the VisualDiffImage table,
    populating MinIO keys but NOT image_element or data_uri fields (those must be regenerated
    from MinIO if needed for display/analysis).

    Used by:
    - image_processor.process_test_case() for cache retrieval
    - Any service that needs to retrieve historical analysis with image references

    Args:
        test_id: Test case ID
        scenario: Test scenario
        vision_model: Vision model name (if None, retrieves the most recent record)
    Returns:
        AnalysisResult object with ImageModel objects populated from VisualDiffImage table, None otherwise
    """
    from django.db import connection

    try:
        from qm_app.models.visual_diff_models import VisualDiffTestAnalysis

        query = VisualDiffTestAnalysis.objects.filter(
            test_id=test_id,
            scenario=scenario,
        )

        if vision_model:
            query = query.filter(vision_model=vision_model)

        if analysis_mode:
            query = query.filter(analysis_mode=analysis_mode)

        # Prefetch related images to avoid N+1 queries
        db_record = query.prefetch_related('images').order_by('-analyzed_at').first()

        if not db_record:
            model_info = f", vision_model={vision_model}" if vision_model else ""
            logger.debug(f"No DB record found for test_id={test_id}, scenario={scenario}{model_info}")
            return None

        logger.info(
            f"Found DB record for test_id={test_id}, scenario={scenario}, "
            f"vision_model={db_record.vision_model}, analyzed_at={db_record.analyzed_at}"
        )

        # Reconstruct ImageModel objects from VisualDiffImage table
        image_models = []
        for img in db_record.images.all():
            image_model = ImageModel(
                screenshot_name=img.screenshot_name,
                baseline_minio_key=img.baseline_minio_key,
                current_minio_key=img.current_minio_key,
                mismatch_minio_key=img.mismatch_minio_key,
                baseline_image_url=img.original_urls.get('baseline'),
                current_image_url=img.original_urls.get('current'),
                mismatch_image_url=img.original_urls.get('mismatch'),
                # Note: image_element and data_uri fields remain None
                # They must be regenerated from MinIO if needed
            )
            image_models.append(image_model)

        # Reconstruct TestCase object with image models
        test_case = TestCase(
            test_id=db_record.test_id,
            scenario=db_record.scenario,
            test_url=db_record.test_url or '',
            match_result=db_record.match_result or '',
            compare_result=db_record.compare_result or '',
            images=image_models,
            report_type=ReportType(db_record.report_type) if db_record.report_type else ReportType.UNKNOWN,
            timestamp=db_record.analyzed_at,
            group_name=db_record.group_name or '',
        )

        # Parse differences from JSON
        differences = _parse_differences(db_record.differences or [])

        # Parse image_results from JSON
        image_results = _parse_image_results(db_record.image_results or [], image_models)

        # Extract cost_metrics from database record
        usage_metrics = None
        if hasattr(db_record, 'cost_metrics') and db_record.cost_metrics:
            usage_metrics = db_record.cost_metrics  # Already a dict from JSONField

        # Reconstruct AnalysisResult with usage_metrics
        analysis_result = AnalysisResult(
            test_case=test_case,
            image_results=image_results,
            differences=differences,
            total_differences=db_record.total_differences,
            severity=SeverityLevel(db_record.severity) if db_record.severity else None,
            test_likely_passed=db_record.test_likely_passed,
            needs_human_review=db_record.needs_human_review,
            vision_model=db_record.vision_model,
            vision_analysis_time=db_record.vision_analysis_time,
            raw_response=db_record.raw_response or '',
            analyzed_at=db_record.analyzed_at,
            usage_metrics=usage_metrics,
        )

        return analysis_result

    except Exception as e:
        logger.error(
            f"Failed to retrieve analysis result from database for "
            f"test_id={test_id}, scenario={scenario}: {e}",
            exc_info=True
        )
        return None
    finally:
        try:
            connection.close()
        except Exception as close_error:
            logger.warning(f"Error closing database connection: {close_error}")


def get_reports_list(
    jenkins_url_filter: Optional[str] = None,
    analysis_mode_filter: Optional[str] = None,
    days_limit: int = 7
):
    """
    Get list of analysis reports with intelligent filtering.

    Rules:
    1. Only fetch reports from last N days (default 7)
    2. For same jenkins_url + vision_model combination, only return the latest report
    3. Apply optional jenkins_url filter (case-insensitive partial match)
    4. Apply optional analysis_mode filter

    Args:
        jenkins_url_filter: Optional partial match filter for jenkins_url
        analysis_mode_filter: Optional exact match filter for analysis_mode
        days_limit: Number of days to look back (default 7)

    Returns:
        QuerySet of VisualDiffAnalysisReport objects, ordered by analyzed_at desc
    """
    from django.db import connection
    from django.utils import timezone
    from datetime import timedelta
    from django.db.models import Max

    try:
        from qm_app.models.visual_diff_models import VisualDiffAnalysisReport

        # Calculate cutoff date (last N days)
        cutoff_date = timezone.now() - timedelta(days=days_limit)

        # Base query: reports within date range
        queryset = VisualDiffAnalysisReport.objects.filter(
            analyzed_at__gte=cutoff_date
        )

        # Apply jenkins_url filter if provided
        if jenkins_url_filter:
            queryset = queryset.filter(jenkins_url__icontains=jenkins_url_filter)

        # Apply analysis_mode filter if provided
        if analysis_mode_filter:
            queryset = queryset.filter(analysis_mode=analysis_mode_filter)

        # Get latest report ID for each (jenkins_url, vision_model, analysis_mode) combination
        # Using subquery to find max analyzed_at per group, then filter to those IDs
        latest_reports = (
            queryset
            .values('jenkins_url', 'vision_model', 'analysis_mode')
            .annotate(latest_time=Max('analyzed_at'))
        )

        # Build list of (jenkins_url, vision_model, analyzed_at) tuples for filtering
        latest_criteria = [
            (r['jenkins_url'], r['vision_model'], r['latest_time'])
            for r in latest_reports
        ]

        # Filter to only include reports matching latest criteria
        from django.db.models import Q
        if latest_criteria:
            q_objects = Q()
            for jenkins_url, vision_model, analyzed_at in latest_criteria:
                q_objects |= Q(
                    jenkins_url=jenkins_url,
                    vision_model=vision_model,
                    analyzed_at=analyzed_at
                )
            queryset = queryset.filter(q_objects)
        else:
            # No matching reports, return empty queryset
            queryset = queryset.none()

        # Order by analyzed_at descending
        queryset = queryset.order_by('-analyzed_at')

        logger.info(
            f"Fetched {queryset.count()} unique reports (latest per jenkins_url+model) "
            f"from last {days_limit} days"
        )

        return queryset

    except Exception as e:
        logger.error(f"Failed to fetch reports list: {e}", exc_info=True)
        # Return empty queryset on error
        from qm_app.models.visual_diff_models import VisualDiffAnalysisReport
        return VisualDiffAnalysisReport.objects.none()
    finally:
        try:
            connection.close()
        except Exception as close_error:
            logger.warning(f"Error closing database connection: {close_error}")


def get_report_with_details(
    report_id: int,
    generate_presigned_urls: bool = True,
    presigned_url_expiry: int = 3600,
    include_feature_context_urls: bool = True
) -> Optional[Dict]:
    """
    Get analysis report with all test analyses and image data.
    Optionally generates MinIO presigned URLs for images.

    This function encapsulates all database query logic for retrieving
    a complete report, following the service layer pattern.

    Args:
        report_id: Report ID to retrieve
        generate_presigned_urls: Whether to generate MinIO presigned URLs
        presigned_url_expiry: Presigned URL expiry time in seconds (default 1 hour)
        include_feature_context_urls: Whether to generate presigned URLs for feature context images

    Returns:
        Dictionary with report data, test analyses, and images, or None if not found
    """
    from django.db import connection

    try:
        from qm_app.models.visual_diff_models import VisualDiffAnalysisReport

        # Query report with prefetched test analyses and images
        report = (
            VisualDiffAnalysisReport.objects
            .prefetch_related('test_analyses__images')
            .filter(id=report_id)
            .first()
        )

        if not report:
            logger.warning(f"Report {report_id} not found")
            return None

        # Build report dictionary
        report_data = {
            'id': report.id,
            'jenkins_url': report.jenkins_url,
            'vision_model': report.vision_model,
            'total_tests': report.total_tests,
            'failed_tests': report.failed_tests,
            'passed_tests': report.passed_tests,
            'needs_review_tests': report.needs_review_tests,
            'total_differences': report.total_differences,
            'total_groups': report.total_groups,
            'category_counts': report.category_counts,
            'severity_distribution': report.severity_distribution,
            'group_stats': report.group_stats,
            'analyzed_at': report.analyzed_at.isoformat(),
            'analysis_mode': getattr(report, 'analysis_mode', 'standard'),
            'analysis_mode_display': _get_analysis_mode_display(
                getattr(report, 'analysis_mode', 'standard')
            ),
            'feature_context': None,
            'cost_metrics': getattr(report, 'cost_metrics', None),
            'test_analyses': []
        }

        # Generate presigned URLs if requested
        presigned_url_func = None
        visual_diff_bucket = None
        # if generate_presigned_urls:
        #     try:
        #         from django.conf import settings
        #         from qm_app.services.image_convert_service.minio_storage_service import MinIOStorageService

        #         # Get bucket names from Django settings
        #         reference_images_bucket = getattr(
        #             settings, 'MINIO_REFERENCE_IMAGES_BUCKET', 'visual-diff-reference'
        #         )
        #         visual_diff_bucket = getattr(
        #             settings, 'MINIO_VISUAL_DIFF_BUCKET', 'visual-diff-images'
        #         )

        #         def _make_presigned_url(bucket_name, key):
        #             minio_service = MinIOStorageService(bucket_name=bucket_name)
        #             return minio_service.get_presigned_url(key)

        #         presigned_url_func = _make_presigned_url
        #     except ImportError:
        #         logger.warning("MinIO service not available, skipping presigned URL generation")

        # Handle feature_context with presigned URLs
        if hasattr(report, 'feature_context') and report.feature_context:
            feature_ctx = report.feature_context
            feature_context_data = {
                'change_description': feature_ctx.get('change_description', ''),
                'minio_object_keys': feature_ctx.get('minio_object_keys', []),
            }
            # convert to FeatureChangeContext Object and generate URLs
            feature_context_obj = FeatureChangeContext(**feature_context_data)
            feature_context_obj.get_presigned_urls()  # Generates and stores presigned URLs
            # Note: get_data_uris() is expensive (fetches from MinIO), only call when needed

            # # Generate presigned URLs for reference images using MINIO_REFERENCE_IMAGES_BUCKET
            # if include_feature_context_urls and presigned_url_func and reference_images_bucket:
            #     reference_urls = []
            #     for key in feature_ctx.get('minio_object_keys', []):
            #         url = presigned_url_func(reference_images_bucket, key)
            #         if url:
            #             reference_urls.append(url)
            #     feature_context_data['reference_image_urls'] = reference_urls

            report_data['feature_context'] = feature_context_obj.to_dict()

        # Build test analyses data
        for test_analysis in report.test_analyses.all():
            test_data = {
                'id': test_analysis.id,
                'test_id': test_analysis.test_id,
                'scenario': test_analysis.scenario,
                'test_url': test_analysis.test_url,
                'report_type': test_analysis.report_type,
                'group_name': test_analysis.group_name,
                'match_result': test_analysis.match_result,
                'compare_result': test_analysis.compare_result,
                'total_differences': test_analysis.total_differences,
                'severity': test_analysis.severity,
                'test_likely_passed': test_analysis.test_likely_passed if test_analysis.test_likely_passed is not None else False,
                'needs_human_review': test_analysis.needs_human_review,
                'vision_analysis_time': test_analysis.vision_analysis_time,
                'differences': test_analysis.differences,
                'image_results': test_analysis.image_results,
                'analyzed_at': test_analysis.analyzed_at.isoformat(),
                'cost_metrics': getattr(test_analysis, 'cost_metrics', None),
                'images': []
            }

            # Add image data with optional presigned URLs using MINIO_VISUAL_DIFF_BUCKET
            for image in test_analysis.images.all():
                image_data = {
                    'screenshot_name': image.screenshot_name,
                    'baseline_minio_key': image.baseline_minio_key,
                    'current_minio_key': image.current_minio_key,
                    'mismatch_minio_key': image.mismatch_minio_key,
                    'original_urls': image.original_urls,
                    'created_at': image.created_at.isoformat(),
                }

                # Generate presigned URLs if function is available using visual diff bucket
                if presigned_url_func and visual_diff_bucket:
                    if image.baseline_minio_key:
                        image_data['baseline_presigned_url'] = presigned_url_func(visual_diff_bucket, image.baseline_minio_key)
                    if image.current_minio_key:
                        image_data['current_presigned_url'] = presigned_url_func(visual_diff_bucket, image.current_minio_key)
                    if image.mismatch_minio_key:
                        image_data['mismatch_presigned_url'] = presigned_url_func(visual_diff_bucket, image.mismatch_minio_key)

                test_data['images'].append(image_data)

            report_data['test_analyses'].append(test_data)

        logger.info(
            f"Retrieved report {report_id} with {len(report_data['test_analyses'])} test analyses"
        )
        return report_data

    except Exception as e:
        logger.error(f"Failed to retrieve report {report_id}: {e}", exc_info=True)
        return None
    finally:
        try:
            connection.close()
        except Exception as close_error:
            logger.warning(f"Error closing database connection: {close_error}")


def _parse_differences(differences_json: List[dict]) -> List[DifferenceDetail]:
    """
    Parse differences JSON to DifferenceDetail objects.

    Args:
        differences_json: List of difference dictionaries from database

    Returns:
        List of DifferenceDetail objects
    """
    differences = []
    for diff_dict in differences_json:
        try:
            differences.append(DifferenceDetail(
                category=DifferenceCategory(diff_dict['category']),
                confidence=diff_dict.get('confidence', 0.0),
                location_description=diff_dict.get('location_description', ''),
                screenshot_name=diff_dict.get('screenshot_name', ''),
                location_bounds=diff_dict.get('location_bounds'),
                baseline_value=diff_dict.get('baseline_value'),
                current_value=diff_dict.get('current_value'),
                summary=diff_dict.get('summary', ''),
            ))
        except (KeyError, ValueError) as e:
            logger.warning(f"Failed to parse difference: {e}")
            continue
    return differences


def _parse_image_results(
    image_results_json: List[dict],
    image_models: List[ImageModel]
) -> List[ImageAnalysisResult]:
    """
    Parse image_results JSON to ImageAnalysisResult objects with MinIO keys.

    Args:
        image_results_json: List of image result dictionaries from database
        image_models: List of reconstructed ImageModel objects from VisualDiffImage table

    Returns:
        List of ImageAnalysisResult objects
    """
    image_results = []

    # Create a mapping of screenshot_name to ImageModel for quick lookup
    image_model_map = {img.screenshot_name: img for img in image_models}

    for img_result_dict in image_results_json:
        try:
            screenshot_name = img_result_dict.get('screenshot_name', 'unknown')

            # Get the corresponding ImageModel or create a minimal one
            image_model = image_model_map.get(screenshot_name)
            if not image_model:
                logger.warning(f"ImageModel not found for {screenshot_name}, creating minimal model")
                image_model = ImageModel(screenshot_name=screenshot_name)

            # Parse differences for this image
            img_differences = _parse_differences(img_result_dict.get('differences', []))

            # Create ImageAnalysisResult
            image_results.append(ImageAnalysisResult(
                image_model=image_model,
                differences=img_differences,
                total_differences=img_result_dict.get('total_differences', 0),
                severity=SeverityLevel(img_result_dict['severity']) if img_result_dict.get('severity') else None,
                test_likely_passed=img_result_dict.get('test_likely_passed'),
                needs_human_review=img_result_dict.get('needs_human_review'),
                vision_analysis_time=img_result_dict.get('vision_analysis_time'),
                error_message=img_result_dict.get('error_message'),
            ))
        except (KeyError, ValueError) as e:
            logger.warning(f"Failed to parse image result: {e}")
            continue

    return image_results


def _get_analysis_mode_display(mode: str) -> str:
    """Get human-readable display name for analysis mode."""
    mode_names = {
        'standard': 'Standard Analysis',
        'regression': 'Regression Testing',
        'feature_change': 'Feature Change'
    }
    return mode_names.get(mode, mode)
