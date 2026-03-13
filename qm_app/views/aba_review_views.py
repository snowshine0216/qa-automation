# Removed unused import: from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from asgiref.sync import sync_to_async
from pathlib import Path
import json
from datetime import datetime

from qm_app.services.aba_v2.aba_review.aba_review import ABAReview
from qm_app.services.aba_v2.aba_review.db_utils import (
    update_reason_by_id,
    get_reason_by_id,
    get_all_reasons_by_build_number,
    get_distinct_build_numbers
)

from qm_app.utils.logger import app_logger as logger


# Create async version of render for better performance
async def async_render(request, template_name, context=None):
    """
    Async wrapper for Django render that properly handles template rendering
    in async context without StreamingHttpResponse warnings.
    """
    from django.template.loader import get_template
    from django.http import HttpResponse

    # Get template and render it asynchronously
    template = get_template(template_name)

    # Render template content synchronously in thread pool
    content = await sync_to_async(template.render, thread_sensitive=True)(context, request)

    # Return HttpResponse with rendered content
    return HttpResponse(content)


@csrf_exempt
@login_required(login_url='login')
async def aba_review_home(request):
    """
    ABA Review homepage with build selector and recent reports.
    """
    user = await request.auser()
    logger.info(f"Loading ABA Review home page for user: {user.username}")

    try:
        # Get distinct build numbers from ABA Test Analysis Summary
        distinct_builds = await get_distinct_build_numbers(limit=20)

        # Get recent reports (from reports directory)
        reports_dir = Path('reports')
        recent_reports = []
        if reports_dir.exists():
            # Find aba_review_*.html files
            review_files = list(reports_dir.glob('aba_review_*.html'))
            review_files.sort(key=lambda x: x.stat().st_mtime, reverse=True)

            for file_path in review_files[:10]:  # Latest 10 reports
                file_stat = file_path.stat()
                recent_reports.append({
                    'filename': file_path.name,
                    'build_number': file_path.name.replace('aba_review_', '').replace('.html', ''),
                    'created_date': datetime.fromtimestamp(file_stat.st_mtime).strftime('%Y-%m-%d %H:%M'),
                    'size': f"{file_stat.st_size / 1024:.1f} KB"
                })

        context = {
            'current_section': 'aba_review',
            'builds': distinct_builds,
            'recent_reports': recent_reports,
            'page_title': 'ABA Review'
        }

        return await async_render(request, 'aba/aba_review.html', context)

    except Exception as e:
        logger.error(f"Error loading ABA Review home page: {str(e)}")
        return JsonResponse({
            'error': f'Failed to load ABA Review page: {str(e)}'
        }, status=500)


@login_required(login_url='login')
@require_http_methods(["POST"])
@csrf_exempt
async def generate_aba_review_api(request):
    """
    API endpoint to generate ABA Review analysis for a given build number.
    """
    try:
        data = json.loads(request.body)
        build_number = data.get('build_number', '').strip()

        if not build_number:
            return JsonResponse({
                'error': 'Build number is required'
            }, status=400)

        logger.info(f"Starting ABA Review generation for build: {build_number}")

        # Create ABA Review instance and run smart analysis
        review = ABAReview(build_number)
        summary, detail_data = await review.run_review_analysis()

        # # Calculate the correct count based on the reason
        # reason_match_correct_cnt = len(list(filter(lambda x: x.reason == "correct" and x.failure_type and x.failure_type == 2, detail_data)))
        # reason_similar_correct_cnt = len(list(filter(lambda x: x.reason == "correct" and x.failure_type and x.failure_type == 3, detail_data)))
        # match_correct_cnt = summary.match_tp_cnt + summary.match_tn_cnt + reason_match_correct_cnt
        # similar_correct_cnt = summary.similar_tp_cnt + summary.similar_tn_cnt + reason_similar_correct_cnt
        # match_incorrect_cnt = summary.match_fp_cnt + summary.match_fn_cnt - reason_match_correct_cnt
        # similar_incorrect_cnt = summary.similar_fp_cnt + summary.similar_fn_cnt - reason_similar_correct_cnt

        # Get accuracy metrics from review instance
        accuracy, precision, recall, f1_score = review.calculate_accuracy()

        # Convert summary to dict for JSON response
        summary_dict = {
            'build_number': summary.build_number,
            'total_cnt': summary.total_cnt,
            'no_review_cnt': summary.no_review_cnt,
            'tp_cnt': summary.tp_cnt,
            'tn_cnt': summary.tn_cnt,
            'fp_cnt': summary.fp_cnt,
            'fn_cnt': summary.fn_cnt,
            'match_tp_cnt': summary.match_tp_cnt,
            'match_tn_cnt': summary.match_tn_cnt,
            'match_fp_cnt': summary.match_fp_cnt,
            'match_fn_cnt': summary.match_fn_cnt,
            'similar_tp_cnt': summary.similar_tp_cnt,
            'similar_tn_cnt': summary.similar_tn_cnt,
            'similar_fp_cnt': summary.similar_fp_cnt,
            'similar_fn_cnt': summary.similar_fn_cnt,
            'accuracy': round(accuracy, 2),
            'precision': round(precision, 2),
            'recall': round(recall, 2),
            'f1_score': round(f1_score, 2),
            'total_reviewed': summary.total_cnt - summary.no_review_cnt
        }

        # Convert detail data to list of dicts
        detail_list = []
        for detail in detail_data[:100]:  # Limit to first 100 for response size
            detail_list.append({
                'test_result_id': detail.test_result_id,
                'test_name': detail.test_name,
                'actual_note_title': detail.actual_note_title,
                'expected_note_title': detail.expected_note_title,
                'note_source': detail.note_source,
                'actual_note_id': detail.actual_note_id,
                'expected_note_id': detail.expected_note_id,
                'actual_category_id': detail.actual_category_id,
                'expected_category_id': detail.expected_category_id,
                'failure_type': detail.failure_type,
                'reason': getattr(detail, 'reason', '')
            })

        logger.info(f"ABA Review analysis completed for build {build_number}. Accuracy: {accuracy:.2f}%")

        return JsonResponse({
            'success': True,
            'summary': summary_dict,
            'detail_sample': detail_list,
            'detail_count': len(detail_data),
            'message': f'Analysis completed for build {build_number}'
        })

    except json.JSONDecodeError:
        logger.error("Invalid JSON in request body")
        return JsonResponse({
            'error': 'Invalid JSON in request body'
        }, status=400)
    except Exception as e:
        logger.error(f"Error generating ABA Review: {str(e)}")
        return JsonResponse({
            'error': f'Failed to generate review: {str(e)}'
        }, status=500)


@csrf_exempt
@login_required(login_url='login')
async def aba_review_detail(request, build_number: str):
    """
    View detailed ABA Review analysis for a specific build.
    """
    logger.info(f"Loading ABA Review detail for build: {build_number}")

    try:
        # Create ABA Review instance and get existing analysis
        review = ABAReview(build_number)
        summary, detail_data = await review.get_existing_analysis()

        if not summary or (summary.match_tp_cnt + summary.match_tn_cnt) == 0 or len(detail_data) == 0:
            # No existing analysis, redirect to generate one
            logger.info(f"No existing analysis found for build {build_number}, running analysis")
            summary, detail_data = await review.run_review_analysis()

        # Get all reasons for this build
        reasons_dict = await get_all_reasons_by_build_number(build_number)

        # Add reasons to detail_data
        for detail in detail_data:
            if detail.id:
                detail.reason = reasons_dict.get(detail.id, "")
            else:
                detail.reason = ""

        # Calculate accuracy and other metrics using the review instance
        accuracy, precision, recall, f1_score = review.calculate_accuracy()
        total_reviewed = summary.total_cnt - summary.no_review_cnt

        context = {
            'current_section': 'aba_review',
            'build_number': build_number,
            'summary': summary,
            'detail_data': detail_data,
            'accuracy': round(accuracy, 2),
            'precision': round(precision, 2),
            'recall': round(recall, 2),
            'f1_score': round(f1_score, 2),
            'total_reviewed': total_reviewed,
            'page_title': f'ABA Review - {build_number}'
        }

        return await async_render(request, 'aba/aba_review_detail.html', context)

    except Exception as e:
        logger.error(f"Error loading ABA Review detail for build {build_number}: {str(e)}")
        return JsonResponse({
            'error': f'Failed to load review detail: {str(e)}'
        }, status=500)


@csrf_exempt
@login_required(login_url='login')
@require_http_methods(["GET"])
async def get_build_list_api(request):
    """
    API endpoint to get list of available builds for ABA Review.
    """
    try:
        # Get distinct build numbers from ABA Test Analysis Summary
        distinct_builds = await get_distinct_build_numbers(limit=50)

        return JsonResponse({
            'success': True,
            'builds': distinct_builds
        })

    except Exception as e:
        logger.error(f"Error fetching build list: {str(e)}")
        return JsonResponse({
            'error': f'Failed to fetch build list: {str(e)}'
        }, status=500)


@csrf_exempt
@login_required(login_url='login')
@require_http_methods(["POST"])
async def update_test_reason_api(request):
    """
    API endpoint to update the reason for a test result.
    """
    try:
        data = json.loads(request.body)
        record_id = data.get('id')
        reason = data.get('reason', '').strip()
        build_number = data.get('build_number')

        if not record_id:
            return JsonResponse({
                'error': 'id is required'
            }, status=400)

        logger.info(f"Updating reason for id {record_id}: '{reason}'")

        # Update the reason in the database
        success = await update_reason_by_id(
            id=int(record_id),
            reason=reason,
            build_number=build_number
        )

        if success:
            return JsonResponse({
                'success': True,
                'message': 'Reason updated successfully'
            })
        else:
            return JsonResponse({
                'error': 'Failed to update reason'
            }, status=500)

    except json.JSONDecodeError:
        logger.error("Invalid JSON in request body")
        return JsonResponse({
            'error': 'Invalid JSON in request body'
        }, status=400)
    except ValueError as e:
        logger.error(f"Invalid id: {str(e)}")
        return JsonResponse({
            'error': 'Invalid id'
        }, status=400)
    except Exception as e:
        logger.error(f"Error updating test reason: {str(e)}")
        return JsonResponse({
            'error': f'Failed to update reason: {str(e)}'
        }, status=500)


@csrf_exempt
@login_required(login_url='login')
@require_http_methods(["GET"])
async def get_test_reason_api(request, record_id: int):
    """
    API endpoint to get the reason for a test result.
    """
    try:
        logger.info(f"Getting reason for id {record_id}")

        # Get the reason from the database
        reason = await get_reason_by_id(record_id)

        return JsonResponse({
            'success': True,
            'reason': reason
        })

    except Exception as e:
        logger.error(f"Error getting test reason: {str(e)}")
        return JsonResponse({
            'error': f'Failed to get reason: {str(e)}'
        }, status=500)
