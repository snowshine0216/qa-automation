"""
ABA Report User Analytics Views
    Handles user behavior tracking data for ABA reports and analytics dashboard
"""

import json
import logging
from datetime import datetime, date, timedelta
from django.http import JsonResponse
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.db import transaction
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from qm_app.models.aba_report_user_analytics_model import ABAReportUserAnalytics
from qm_app.services.aba_v2.aba_review.aba_user_review import ABAUserAnalyticsService
from qm_app.services.aba_v2.aba_review.models import AnalyticsTimeRange, AnalyticsFilter

logger = logging.getLogger(__name__)


@method_decorator(csrf_exempt, name='dispatch')
class ABAUserAnalyticsTrackView(View):
    """ABA Report Analytics Data Collection API"""

    def post(self, request):
        """
        Receive and store user behavior analytics data

        Expected JSON payload:
        {
            "event_type": "page_open|page_close|link_click|filter_operation|section_toggle|modal_operation|button_click|scroll",
            "report_id": "build_number_or_report_identifier",
            "session_id": "unique_session_identifier",
            "user_id": "user_identifier",
            "timestamp": "ISO_datetime_string",
            "stay_duration": 120,  // for page_close events, in seconds
            "link_type": "test_name|note_id|os_link|details_link",  // for link_click events
            "link_text": "link_display_text",
            "link_url": "actual_link_url",
            "filter_type": "owner",  // for filter_operation events
            "filter_value": "selected_filter_value",
            "result_count": 25,
            "section_id": "section_identifier",  // for section_toggle events
            "section_title": "Section Title",
            "action": "expand|collapse",
            "modal_type": "detail_modal|expand_details",  // for modal_operation events
            "content_type": "note|scenario|log",
            "button_type": "clear_filter|go_to_top|details",  // for button_click events
            "button_text": "button_display_text",
            "scroll_depth": 75,  // for scroll events, percentage
            "page_height": 2000,
            "viewport_height": 800,
            "additional_data": {}  // any additional context data
        }
        """
        try:
            # Parse request data
            if request.content_type == 'application/json':
                data = json.loads(request.body.decode('utf-8'))
            else:
                # Handle form data from sendBeacon
                data = {}
                for key, value in request.POST.items():
                    if key == 'csrfmiddlewaretoken':
                        continue
                    try:
                        # Try to parse JSON values
                        data[key] = json.loads(value)
                    except (json.JSONDecodeError, ValueError):
                        data[key] = value

            # Validate required fields
            required_fields = ['event_type', 'report_id', 'session_id', 'timestamp']
            missing_fields = [field for field in required_fields if field not in data]
            if missing_fields:
                return JsonResponse({
                    'success': False,
                    'error': f'Missing required fields: {", ".join(missing_fields)}'
                }, status=400)

            # Extract and validate event data
            event_type = data.get('event_type')
            if event_type not in ['page_open', 'page_close', 'link_click', 'filter_operation',
                                  'section_toggle', 'modal_operation', 'button_click', 'scroll']:
                return JsonResponse({
                    'success': False,
                    'error': f'Invalid event_type: {event_type}'
                }, status=400)

            # Parse timestamp
            try:
                timestamp_str = data.get('timestamp')
                timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            except (ValueError, AttributeError) as e:
                logger.error(f"Invalid timestamp format: {timestamp_str}, error: {e}")
                timestamp = datetime.now()

            # Extract common fields
            report_id = data.get('report_id', '')
            session_id = data.get('session_id', '')
            user_id = data.get('user_id', 'anonymous')

            # Extract event-specific data
            event_data = self._extract_event_data(data, event_type)

            # Map event types to model action types
            action_type_mapping = {
                'page_open': 'page_view',
                'page_close': 'page_exit',
                'link_click': 'link_click',
                'filter_operation': 'filter_apply',
                'section_toggle': 'section_toggle',
                'modal_operation': 'modal_open',
                'button_click': 'filter_clear',
                'scroll': 'scroll'
            }

            action_type = action_type_mapping.get(event_type, event_type)

            # Adjust action type based on specific data
            if event_type == 'modal_operation' and data.get('action') == 'close':
                action_type = 'modal_close'

            # Prepare action details with all event-specific data
            action_details = {
                'session_id': session_id,
                'user_id': user_id,
                **event_data.get('additional_data', {})
            }

            # Add all event-specific details to action_details
            for key in ['link_type', 'link_text', 'link_url', 'filter_type', 'filter_value',
                        'result_count', 'section_id', 'section_title', 'action', 'modal_type',
                        'content_type', 'button_type', 'button_text', 'scroll_depth',
                        'page_height', 'viewport_height']:
                if key in event_data:
                    action_details[key] = event_data[key]

            # Extract report information from URL path parameter
            report_path = action_details.get('url', '')
            build_number, level_name = self._extract_build_and_level_info(report_path, report_id)

            # Use the path parameter value as the report_path if available
            if report_path:
                # Extract path parameter from URL like: /aba/view-report/?path=/app/reports/aba_summary_11.5.1000.0019_Acceptance.html
                try:
                    from urllib.parse import urlparse, parse_qs
                    parsed_url = urlparse(report_path)
                    query_params = parse_qs(parsed_url.query)
                    if 'path' in query_params:
                        report_path = query_params['path'][0]
                    else:
                        # Fallback to original path if no path parameter
                        report_path = report_path
                except Exception as e:
                    logger.warning(f"Failed to parse URL path parameter: {e}")
                    report_path = f'/aba/report/{report_id}'
            else:
                report_path = f'/aba/report/{report_id}'

            # Get client information
            ip_address = self._get_client_ip(request)
            user_agent = request.META.get('HTTP_USER_AGENT', '')

            # Store analytics data
            with transaction.atomic():
                analytics_record = ABAReportUserAnalytics(
                    ip_address=ip_address,
                    user_agent=user_agent,
                    report_path=report_path,
                    build_number=build_number,
                    level_name=level_name,
                    action_type=action_type,
                    action_details=action_details,
                    duration=data.get('stay_duration'),
                    page_state=event_data.get('page_state', {})
                )
                # Set the timestamp manually since we parsed it from the request
                analytics_record.timestamp = timestamp
                analytics_record.save()

            logger.info(f"Analytics event stored: {event_type} for report {report_id}, session {session_id}")

            return JsonResponse({
                'success': True,
                'message': 'Analytics data recorded successfully',
                'event_id': analytics_record.id
            })

        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in analytics request: {e}")
            return JsonResponse({
                'success': False,
                'error': 'Invalid JSON format'
            }, status=400)

        except Exception as e:
            logger.error(f"Error processing analytics data: {e}")
            return JsonResponse({
                'success': False,
                'error': 'Internal server error'
            }, status=500)

    def _extract_event_data(self, data, event_type):
        """
        Extract event-specific data based on event type
        """
        event_data = {}

        if event_type == 'link_click':
            event_data.update({
                'link_type': data.get('link_type'),
                'link_text': data.get('link_text'),
                'link_url': data.get('link_url'),
                'additional_data': data.get('additional_data', {})
            })

        elif event_type == 'filter_operation':
            event_data.update({
                'filter_type': data.get('filter_type'),
                'filter_value': data.get('filter_value'),
                'result_count': data.get('result_count'),
                'additional_data': data.get('additional_data', {})
            })

        elif event_type == 'section_toggle':
            event_data.update({
                'section_id': data.get('section_id'),
                'section_title': data.get('section_title'),
                'action': data.get('action'),
                'additional_data': data.get('additional_data', {})
            })

        elif event_type == 'modal_operation':
            event_data.update({
                'modal_type': data.get('modal_type'),
                'action': data.get('action'),
                'content_type': data.get('content_type'),
                'additional_data': data.get('additional_data', {})
            })

        elif event_type == 'button_click':
            event_data.update({
                'button_type': data.get('button_type'),
                'button_text': data.get('button_text'),
                'additional_data': data.get('additional_data', {})
            })

        elif event_type == 'scroll':
            event_data.update({
                'scroll_depth': data.get('scroll_depth'),
                'page_height': data.get('page_height'),
                'viewport_height': data.get('viewport_height'),
                'additional_data': data.get('additional_data', {})
            })

        elif event_type in ['page_open', 'page_close']:
            # For page events, include any additional context data
            event_data.update({
                'additional_data': {
                    'url': data.get('url'),
                    'referrer': data.get('referrer'),
                    'user_agent': data.get('user_agent'),
                    'screen_resolution': data.get('screen_resolution'),
                    'viewport_size': data.get('viewport_size'),
                    'total_interactions': data.get('total_interactions'),
                    'interaction_summary': data.get('interaction_summary', {}),
                    **data.get('additional_data', {})
                }
            })

        return event_data

    def _extract_build_and_level_info(self, url, fallback_report_id):
        """
        Extract build number and level name from URL or path
        URL format: /aba/view-report/?path=/app/reports/aba_summary_11.5.1000.0019_Acceptance.html
        """
        build_number = fallback_report_id
        level_name = 'unknown'

        try:
            # First try to extract from URL path parameter
            if url and 'path=' in url:
                from urllib.parse import urlparse, parse_qs
                parsed_url = urlparse(url)
                query_params = parse_qs(parsed_url.query)

                if 'path' in query_params:
                    path_value = query_params['path'][0]
                    # Extract from path like: /app/reports/aba_summary_11.5.1000.0019_Acceptance.html
                    import re

                    # Pattern to match build number (version format like 11.5.1000.0019)
                    build_pattern = r'(\d+\.\d+\.\d+\.\d+)'
                    build_match = re.search(build_pattern, path_value)
                    if build_match:
                        build_number = build_match.group(1)

                    # Pattern to match level name (word after build number and underscore)
                    level_pattern = r'\d+\.\d+\.\d+\.\d+_([A-Za-z]+)'
                    level_match = re.search(level_pattern, path_value)
                    if level_match:
                        level_name = level_match.group(1)

            # Fallback: try to extract from fallback_report_id if it contains the pattern
            elif fallback_report_id and '_' in fallback_report_id:
                import re
                # Check if fallback_report_id contains build and level info
                pattern = r'(\d+\.\d+\.\d+\.\d+)_([A-Za-z]+)'
                match = re.search(pattern, fallback_report_id)
                if match:
                    build_number = match.group(1)
                    level_name = match.group(2)

        except Exception as e:
            logger.warning(f"Failed to extract build and level info: {e}")
            # Keep fallback values
            pass

        return build_number, level_name

    def _get_client_ip(self, request):
        """Extract client IP address from request"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip

    def get(self, request):
        """
        Handle GET requests - return API information
        """
        return JsonResponse({
            'api': 'ABA Report User Analytics Tracking',
            'version': '1.0',
            'methods': ['POST'],
            'description': 'Endpoint for tracking user behavior analytics on ABA reports',
            'supported_events': [
                'page_open', 'page_close', 'link_click', 'filter_operation',
                'section_toggle', 'modal_operation', 'button_click', 'scroll'
            ]
        })


class ABAUserAnalyticsStatsView(View):
    """ABA Report User Behavior Statistics API"""

    def get(self, request):
        """
        Get user behavior statistics data

        Query parameters:
        - report_id: Specific report ID
        - start_date: Start date (YYYY-MM-DD)
        - end_date: End date (YYYY-MM-DD)
        - event_type: Event type filter
        - user_id: User ID filter
        """
        try:
            from django.db.models import Count, Avg, Sum
            from datetime import datetime, timedelta

            # Get query parameters
            report_id = request.GET.get('report_id')
            start_date = request.GET.get('start_date')
            end_date = request.GET.get('end_date')
            event_type = request.GET.get('event_type')
            user_id = request.GET.get('user_id')

            # Build base queryset
            queryset = ABAReportUserAnalytics.objects.all()

            # Apply filters
            if report_id:
                queryset = queryset.filter(build_number=report_id)

            if start_date:
                try:
                    start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
                    queryset = queryset.filter(timestamp__date__gte=start_date)
                except ValueError:
                    return JsonResponse({
                        'success': False,
                        'error': 'Invalid start_date format. Use YYYY-MM-DD'
                    }, status=400)

            if end_date:
                try:
                    end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
                    queryset = queryset.filter(timestamp__date__lte=end_date)
                except ValueError:
                    return JsonResponse({
                        'success': False,
                        'error': 'Invalid end_date format. Use YYYY-MM-DD'
                    }, status=400)

            if event_type:
                # Map frontend event types to model action types
                action_type_mapping = {
                    'page_open': 'page_view',
                    'page_close': 'page_exit',
                    'link_click': 'link_click',
                    'filter_operation': 'filter_apply',
                    'section_toggle': 'section_toggle',
                    'modal_operation': ['modal_open', 'modal_close'],
                    'button_click': 'filter_clear',
                    'scroll': 'scroll'
                }
                mapped_action = action_type_mapping.get(event_type, event_type)
                if isinstance(mapped_action, list):
                    queryset = queryset.filter(action_type__in=mapped_action)
                else:
                    queryset = queryset.filter(action_type=mapped_action)

            if user_id:
                queryset = queryset.filter(action_details__user_id=user_id)

            # Calculate statistics
            total_events = queryset.count()

            # Event type distribution
            event_stats = queryset.values('action_type').annotate(
                count=Count('id')
            ).order_by('-count')

            # User activity (simplified for now)
            user_stats = []

            # Report popularity
            report_stats = queryset.values('build_number').annotate(
                event_count=Count('id')
            ).order_by('-event_count')[:10]  # Top 10 popular reports

            # Average stay duration for page_exit events
            avg_stay_duration = queryset.filter(
                action_type='page_exit',
                duration__isnull=False
            ).aggregate(avg_duration=Avg('duration'))

            # Link click statistics (simplified)
            link_click_stats = queryset.filter(action_type='link_click').count()

            # Filter usage statistics (simplified)
            filter_stats = queryset.filter(action_type='filter_apply').count()

            return JsonResponse({
                'success': True,
                'statistics': {
                    'total_events': total_events,
                    'event_type_distribution': list(event_stats),
                    'top_users': list(user_stats),
                    'popular_reports': list(report_stats),
                    'average_stay_duration_seconds': avg_stay_duration['avg_duration'],
                    'link_click_count': link_click_stats,
                    'filter_usage_count': filter_stats
                },
                'filters_applied': {
                    'report_id': report_id,
                    'start_date': start_date.isoformat() if start_date else None,
                    'end_date': end_date.isoformat() if end_date else None,
                    'event_type': event_type,
                    'user_id': user_id
                }
            })

        except Exception as e:
            logger.error(f"Error generating analytics statistics: {e}")
            return JsonResponse({
                'success': False,
                'error': 'Internal server error'
            }, status=500)


@method_decorator(login_required, name='dispatch')
class ABAUserAnalyticsDashboardView(View):
    """ABA User Analytics Dashboard - Main dashboard view for logged-in users"""

    def get(self, request):
        """
        Display the ABA User Analytics Dashboard
        """
        try:
            # Initialize the analytics service
            analytics_service = ABAUserAnalyticsService()

            # Get time range from query parameters (default to last 30 days)
            days_back = int(request.GET.get('days', 30))
            end_date = date.today()
            start_date = end_date - timedelta(days=days_back)

            time_range = AnalyticsTimeRange(
                start_date=start_date,
                end_date=end_date,
                granularity='daily'
            )

            # Get selected build number from query parameters
            selected_build_number = request.GET.get('build_number', '')

            # Get available builds within the time range
            available_builds = analytics_service.get_available_builds(time_range)

            # Create filters if build number is selected
            filters = None
            if selected_build_number:
                filters = AnalyticsFilter(build_numbers=[selected_build_number])

            # Get overview metrics with optional filters
            overview_metrics = analytics_service.get_overview_metrics(time_range, filters)

            # Get time series data for charts with optional filters
            page_views_series = analytics_service.get_time_series_data(time_range, 'page_views', filters)
            interactions_series = analytics_service.get_time_series_data(time_range, 'interactions', filters)

            # Generate server-side charts as fallback
            chart_paths = None
            use_server_charts = request.GET.get('use_server_charts', 'false').lower() == 'true'

            if use_server_charts:
                try:
                    from qm_app.utils.chart_generator import generate_analytics_charts
                    chart_paths = generate_analytics_charts(page_views_series, interactions_series)
                    logger.info(f"Generated server-side charts: {chart_paths}")
                except Exception as chart_error:
                    logger.error(f"Failed to generate server-side charts: {chart_error}")

            context = {
                'current_section': 'aba_user_analytics',
                'overview_metrics': overview_metrics,
                'page_views_series': json.dumps(page_views_series),
                'interactions_series': json.dumps(interactions_series),
                'available_builds': available_builds,
                'selected_build_number': selected_build_number,
                'time_range': {
                    'start_date': start_date.isoformat(),
                    'end_date': end_date.isoformat(),
                    'days_back': days_back
                },
                'chart_paths': chart_paths,
                'use_server_charts': use_server_charts
            }

            return render(request, 'aba/aba_user_analytics_dashboard.html', context)

        except Exception as e:
            logger.error(f"Error loading analytics dashboard: {str(e)}")
            context = {
                'current_section': 'aba_user_analytics',
                'error_message': 'Failed to load analytics data. Please try again later.',
                'error_details': str(e) if request.user.is_staff else None
            }
            return render(request, 'aba/aba_user_analytics_dashboard.html', context)


class ABAUserAnalyticsDashboardAPIView(LoginRequiredMixin, View):
    """API endpoints for analytics dashboard data"""

    def get(self, request):
        """
        Get analytics data via API

        Query parameters:
        - days: Number of days to look back (default: 30)
        - metric: Metric type (page_views, interactions, avg_duration, unique_sessions)
        - build_numbers: Comma-separated list of build numbers to filter
        - level_names: Comma-separated list of level names to filter
        - granularity: Time granularity (hourly, daily) - auto-determined based on date range
        """
        try:
            analytics_service = ABAUserAnalyticsService()

            # Parse query parameters
            days_back = int(request.GET.get('days', 30))
            metric = request.GET.get('metric', 'page_views')

            # Time range
            end_date = date.today()
            start_date = end_date - timedelta(days=days_back)
            time_range = AnalyticsTimeRange(
                start_date=start_date,
                end_date=end_date,
                granularity='daily'
            )

            # Filters
            build_numbers = request.GET.get('build_numbers', '').split(',') if request.GET.get('build_numbers') else None
            level_names = request.GET.get('level_names', '').split(',') if request.GET.get('level_names') else None

            filters = None
            if build_numbers or level_names:
                filters = AnalyticsFilter(
                    build_numbers=[b.strip() for b in build_numbers if b.strip()] if build_numbers else None,
                    level_names=[l.strip() for l in level_names if l.strip()] if level_names else None
                )

            # Get requested data based on endpoint
            endpoint = request.GET.get('endpoint', 'overview')

            if endpoint == 'overview':
                data = analytics_service.get_overview_metrics(time_range, filters)
            elif endpoint == 'time_series':
                data = analytics_service.get_time_series_data(time_range, metric)
            elif endpoint == 'daily_summary':
                daily_summaries = analytics_service.get_daily_analytics_summary(time_range, filters)
                data = [
                    {
                        'date': summary.date.isoformat(),
                        'build_number': summary.build_number,
                        'level_name': summary.level_name,
                        'total_page_views': summary.total_page_views,
                        'unique_sessions': summary.unique_sessions,
                        'total_interactions': summary.total_interactions,
                        'avg_session_duration': summary.avg_session_duration,
                        'bounce_rate': summary.bounce_rate,
                        'top_clicked_elements': summary.top_clicked_elements
                    }
                    for summary in daily_summaries
                ]
            elif endpoint == 'content_engagement':
                engagement_metrics = analytics_service.get_content_engagement_metrics(time_range, filters)
                data = [
                    {
                        'content_type': metric.content_type,
                        'content_id': metric.content_id,
                        'engagement_score': metric.engagement_score,
                        'click_through_rate': metric.click_through_rate,
                        'time_spent': metric.time_spent,
                        'content_popularity': metric.content_popularity,
                        'interaction_quality': metric.get_interaction_quality()
                    }
                    for metric in engagement_metrics
                ]
            else:
                return JsonResponse({
                    'success': False,
                    'error': f'Unknown endpoint: {endpoint}'
                }, status=400)

            return JsonResponse({
                'success': True,
                'data': data,
                'meta': {
                    'time_range': {
                        'start_date': start_date.isoformat(),
                        'end_date': end_date.isoformat(),
                        'days_back': days_back
                    },
                    'filters': {
                        'build_numbers': build_numbers,
                        'level_names': level_names
                    },
                    'metric': metric,
                    'endpoint': endpoint
                }
            })

        except ValueError as e:
            logger.warning(f"Invalid parameter in analytics API request: {str(e)}")
            return JsonResponse({
                'success': False,
                'error': f'Invalid parameter: {str(e)}'
            }, status=400)
        except Exception as e:
            logger.error(f"Error in analytics dashboard API: {str(e)}")
            return JsonResponse({
                'success': False,
                'error': 'Internal server error'
            }, status=500)
