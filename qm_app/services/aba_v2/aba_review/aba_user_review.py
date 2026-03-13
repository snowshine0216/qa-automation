"""
ABA User Analytics Review Service

This service provides analytics aggregation methods for ABA report user behavior data.
It implements the data models and metrics defined in the product requirements document.
"""

from typing import Dict, List, Optional, Any
import hashlib
from django.db.models import Count, Avg, Q, Max
from django.db.models.functions import TruncDate, TruncHour

from qm_app.models.aba_report_user_analytics_model import ABAReportUserAnalytics
from qm_app.services.aba_v2.aba_review.models import (
    DailyAnalyticsSummary,
    ReportPerformanceMetrics,
    ContentEngagementMetrics,
    AnalyticsTimeRange,
    AnalyticsFilter
)
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set
from qm_app.utils.logger import app_logger as logger


class ABAUserAnalyticsService:
    """Service for aggregating and analyzing ABA user behavior data"""

    def __init__(self):
        self.logger = logger
        self.cache_timeout = 3600  # 1 hour cache timeout

    # ===== Cache Key Generation Methods =====

    def _generate_cache_key(self, method_name: str, time_range: AnalyticsTimeRange, filters: Optional[AnalyticsFilter] = None, **kwargs) -> str:
        """Generate simple cache key for analytics methods"""
        key_parts = [
            'aba_user_analytics_1',
            method_name,
            time_range.start_date.isoformat(),
            time_range.end_date.isoformat(),
            time_range.granularity
        ]

        # Add filters if present
        if filters:
            if filters.build_numbers:
                # Include actual build numbers in cache key, not just count
                sorted_builds = sorted(filters.build_numbers)
                key_parts.append(f"builds_{'-'.join(sorted_builds)}")
            if filters.level_names:
                # Include actual level names in cache key, not just count
                sorted_levels = sorted(filters.level_names)
                key_parts.append(f"levels_{'-'.join(sorted_levels)}")
            if filters.action_types:
                # Include actual action types in cache key, not just count
                sorted_actions = sorted(filters.action_types)
                key_parts.append(f"actions_{'-'.join(sorted_actions)}")

        # Add additional kwargs
        for key, value in kwargs.items():
            key_parts.append(f"{key}_{value}")

        # Create hash for consistent key length
        key_string = "_".join(str(part) for part in key_parts)
        return f"aba_analytics_{hashlib.md5(key_string.encode()).hexdigest()[:12]}"

    def _generate_report_cache_key(self, build_number: str, level_name: str, time_range: AnalyticsTimeRange) -> str:
        """Generate cache key for report-specific metrics"""
        key_string = f"report_metrics_{build_number}_{level_name}_{time_range.start_date}_{time_range.end_date}"
        return f"aba_report_{hashlib.md5(key_string.encode()).hexdigest()[:12]}"

    # ===== Core Analytics Methods =====

    def get_overview_metrics(self, time_range: AnalyticsTimeRange, filters: Optional[AnalyticsFilter] = None) -> Dict[str, Any]:
        """
        Get overview dashboard metrics for the specified time range

        Returns:
        - Total page views
        - Unique sessions count
        - Average session duration
        - Bounce rate
        - Most viewed reports
        - Peak usage hours/days
        """
        try:
            # Check cache first
            cache_key = self._generate_cache_key('overview_metrics', time_range, filters)
            cached_result = safe_cache_get(cache_key)
            if cached_result:
                self.logger.info(f"Cache hit for overview metrics: {cache_key}")
                return cached_result

            # Build base queryset
            queryset = self._build_filtered_queryset(time_range, filters)

            # Total page views
            total_page_views = queryset.filter(action_type='page_view').count()

            # Unique sessions count (based on session_id in action_details)
            unique_sessions = queryset.filter(
                action_details__session_id__isnull=False
            ).values('action_details__session_id').distinct().count()

            # Average session duration (from page_exit events)
            avg_session_duration = queryset.filter(
                action_type='page_exit',
                duration__isnull=False
            ).aggregate(avg_duration=Avg('duration'))['avg_duration'] or 0.0

            # Bounce rate calculation
            bounce_rate = self._calculate_bounce_rate(queryset)

            # Most viewed reports
            most_viewed_reports = self._get_most_viewed_reports(queryset, limit=10)

            # Peak usage analysis
            peak_usage = self._get_peak_usage_patterns(queryset)

            # Additional metrics
            total_interactions = queryset.filter(
                action_type__in=['link_click', 'filter_apply', 'section_toggle', 'modal_open']
            ).count()

            # Filter activity data (now includes IP address information)
            filter_activity = self._get_filter_activity(queryset)

            result = {
                'total_page_views': total_page_views,
                'unique_sessions': unique_sessions,
                'avg_session_duration': round(avg_session_duration, 2),
                'bounce_rate': round(bounce_rate, 4),
                'total_interactions': total_interactions,
                'most_viewed_reports': most_viewed_reports,
                'peak_usage': peak_usage,
                'filter_activity': filter_activity,
                'time_range': {
                    'start_date': time_range.start_date.isoformat(),
                    'end_date': time_range.end_date.isoformat(),
                    'duration_days': time_range.duration_days
                }
            }

            # Cache the result
            if safe_cache_set(cache_key, result, self.cache_timeout):
                self.logger.info(f"Cached overview metrics: {cache_key}")

            return result

        except Exception as e:
            self.logger.error(f"Error getting overview metrics: {str(e)}")
            raise

    def get_daily_analytics_summary(self, time_range: AnalyticsTimeRange, filters: Optional[AnalyticsFilter] = None) -> List[DailyAnalyticsSummary]:
        """Get daily aggregated analytics summaries"""
        try:
            # Check cache first
            cache_key = self._generate_cache_key('daily_analytics_summary', time_range, filters)
            cached_result = safe_cache_get(cache_key)
            if cached_result:
                self.logger.info(f"Cache hit for daily analytics summary: {cache_key}")
                # Convert cached data back to DailyAnalyticsSummary objects
                return [DailyAnalyticsSummary(**item) if isinstance(item, dict) else item for item in cached_result]

            queryset = self._build_filtered_queryset(time_range, filters)

            # Group by date and build/level
            daily_data = queryset.annotate(
                date=TruncDate('timestamp')
            ).values('date', 'build_number', 'level_name').annotate(
                page_views=Count('id', filter=Q(action_type='page_view')),
                interactions=Count('id', filter=Q(action_type__in=['link_click', 'filter_apply', 'section_toggle', 'modal_open'])),
                avg_duration=Avg('duration', filter=Q(action_type='page_exit', duration__isnull=False))
            ).order_by('date', 'build_number', 'level_name')

            summaries = []
            for data in daily_data:
                if data['page_views'] > 0:  # Only include days with actual activity
                    # Calculate unique sessions for this day/build/level
                    day_queryset = queryset.filter(
                        timestamp__date=data['date'],
                        build_number=data['build_number'],
                        level_name=data['level_name']
                    )
                    unique_sessions = day_queryset.values('action_details__session_id').distinct().count()

                    # Calculate bounce rate for this subset
                    bounce_rate = self._calculate_bounce_rate(day_queryset)

                    # Get top clicked elements for this day
                    top_clicked = self._get_top_clicked_elements(day_queryset, limit=5)

                    summary = DailyAnalyticsSummary(
                        date=data['date'],
                        build_number=data['build_number'],
                        level_name=data['level_name'],
                        total_page_views=data['page_views'],
                        unique_sessions=unique_sessions,
                        total_interactions=data['interactions'],
                        avg_session_duration=data['avg_duration'] or 0.0,
                        bounce_rate=bounce_rate,
                        top_clicked_elements=top_clicked
                    )
                    summaries.append(summary)

            # Cache the result (convert dataclass objects to dicts for caching)
            cache_data = [
                {
                    'date': summary.date,
                    'build_number': summary.build_number,
                    'level_name': summary.level_name,
                    'total_page_views': summary.total_page_views,
                    'unique_sessions': summary.unique_sessions,
                    'total_interactions': summary.total_interactions,
                    'avg_session_duration': summary.avg_session_duration,
                    'bounce_rate': summary.bounce_rate,
                    'top_clicked_elements': summary.top_clicked_elements
                }
                for summary in summaries
            ]
            if safe_cache_set(cache_key, cache_data, self.cache_timeout):
                self.logger.info(f"Cached daily analytics summary: {cache_key}")

            return summaries

        except Exception as e:
            self.logger.error(f"Error getting daily analytics summary: {str(e)}")
            raise

    def get_report_performance_metrics(self, build_number: str, level_name: str, time_range: AnalyticsTimeRange) -> ReportPerformanceMetrics:
        """Get performance metrics for a specific report"""
        try:
            # Check cache first
            cache_key = self._generate_report_cache_key(build_number, level_name, time_range)
            cached_result = safe_cache_get(cache_key)
            if cached_result:
                self.logger.info(f"Cache hit for report performance metrics: {cache_key}")
                return ReportPerformanceMetrics(**cached_result) if isinstance(cached_result, dict) else cached_result

            queryset = ABAReportUserAnalytics.objects.filter(
                build_number=build_number,
                level_name=level_name,
                timestamp__date__gte=time_range.start_date,
                timestamp__date__lte=time_range.end_date
            )

            # Basic metrics
            total_views = queryset.filter(action_type='page_view').count()
            unique_viewers = queryset.filter(action_type='page_view').values('ip_address').distinct().count()

            # Average time on page
            avg_time_on_page = queryset.filter(
                action_type='page_exit',
                duration__isnull=False
            ).aggregate(avg_time=Avg('duration'))['avg_time'] or 0.0

            # Interaction rate (interactions per page view)
            total_interactions = queryset.filter(
                action_type__in=['link_click', 'filter_apply', 'section_toggle', 'modal_open']
            ).count()
            interaction_rate = (total_interactions / total_views * 100) if total_views > 0 else 0.0

            # Popular sections
            popular_sections = self._get_popular_sections(queryset)

            # Common filters
            common_filters = self._get_common_filters(queryset)

            # Exit rate (page exits / page views)
            total_exits = queryset.filter(action_type='page_exit').count()
            exit_rate = (total_exits / total_views) if total_views > 0 else 0.0

            result = ReportPerformanceMetrics(
                build_number=build_number,
                level_name=level_name,
                total_views=total_views,
                unique_viewers=unique_viewers,
                avg_time_on_page=avg_time_on_page,
                interaction_rate=interaction_rate,
                popular_sections=popular_sections,
                common_filters=common_filters,
                exit_rate=exit_rate
            )

            # Cache the result (convert dataclass to dict for caching)
            cache_data = {
                'build_number': result.build_number,
                'level_name': result.level_name,
                'total_views': result.total_views,
                'unique_viewers': result.unique_viewers,
                'avg_time_on_page': result.avg_time_on_page,
                'interaction_rate': result.interaction_rate,
                'popular_sections': result.popular_sections,
                'common_filters': result.common_filters,
                'exit_rate': result.exit_rate
            }
            if safe_cache_set(cache_key, cache_data, self.cache_timeout):
                self.logger.info(f"Cached report performance metrics: {cache_key}")

            return result

        except Exception as e:
            self.logger.error(f"Error getting report performance metrics: {str(e)}")
            raise

    def get_content_engagement_metrics(self, time_range: AnalyticsTimeRange, filters: Optional[AnalyticsFilter] = None) -> List[ContentEngagementMetrics]:
        """Get engagement metrics for different content types"""
        try:
            # Check cache first
            cache_key = self._generate_cache_key('content_engagement_metrics', time_range, filters)
            cached_result = safe_cache_get(cache_key)
            if cached_result:
                self.logger.info(f"Cache hit for content engagement metrics: {cache_key}")
                return [ContentEngagementMetrics(**item) if isinstance(item, dict) else item for item in cached_result]

            queryset = self._build_filtered_queryset(time_range, filters)

            engagement_metrics = []

            # Analyze different content types
            content_types = ['test_name', 'note', 'section', 'filter', 'modal', 'button']

            for content_type in content_types:
                metrics = self._analyze_content_type_engagement(queryset, content_type)
                engagement_metrics.extend(metrics)

            # Cache the result (convert dataclass objects to dicts for caching)
            cache_data = [
                {
                    'content_type': metric.content_type,
                    'content_id': metric.content_id,
                    'engagement_score': metric.engagement_score,
                    'click_through_rate': metric.click_through_rate,
                    'time_spent': metric.time_spent,
                    'user_feedback_implicit': metric.user_feedback_implicit
                }
                for metric in engagement_metrics
            ]
            if safe_cache_set(cache_key, cache_data, self.cache_timeout):
                self.logger.info(f"Cached content engagement metrics: {cache_key}")

            return engagement_metrics

        except Exception as e:
            self.logger.error(f"Error getting content engagement metrics: {str(e)}")
            raise

    # ===== Helper Methods =====

    def _build_filtered_queryset(self, time_range: AnalyticsTimeRange, filters: Optional[AnalyticsFilter] = None):
        """Build a filtered queryset based on time range and filters"""
        queryset = ABAReportUserAnalytics.objects.filter(
            timestamp__date__gte=time_range.start_date,
            timestamp__date__lte=time_range.end_date
        )

        if filters:
            if filters.build_numbers:
                queryset = queryset.filter(build_number__in=filters.build_numbers)
            if filters.level_names:
                queryset = queryset.filter(level_name__in=filters.level_names)
            if filters.action_types:
                queryset = queryset.filter(action_type__in=filters.action_types)
            if filters.ip_ranges:
                # Simple IP filtering - can be enhanced for CIDR ranges
                ip_conditions = Q()
                for ip_range in filters.ip_ranges:
                    ip_conditions |= Q(ip_address__startswith=ip_range)
                queryset = queryset.filter(ip_conditions)

        return queryset

    def _calculate_bounce_rate(self, queryset) -> float:
        """Calculate bounce rate (sessions with only one page view and minimal interaction)"""
        try:
            # Get sessions with their activity counts
            sessions = queryset.values('action_details__session_id').annotate(
                page_views=Count('id', filter=Q(action_type='page_view')),
                interactions=Count('id', filter=Q(action_type__in=['link_click', 'filter_apply', 'section_toggle', 'modal_open'])),
                max_duration=Max('duration', filter=Q(action_type='page_exit'))
            ).exclude(action_details__session_id__isnull=True)

            total_sessions = sessions.count()
            if total_sessions == 0:
                return 0.0

            # Count bounce sessions (1 page view, ≤1 interaction, <30s duration)
            bounce_sessions = 0
            for session in sessions:
                if (session['page_views'] == 1 and
                    session['interactions'] <= 1 and
                        (session['max_duration'] is None or session['max_duration'] < 30)):
                    bounce_sessions += 1

            return bounce_sessions / total_sessions

        except Exception as e:
            self.logger.warning(f"Error calculating bounce rate: {str(e)}")
            return 0.0

    def _get_most_viewed_reports(self, queryset, limit: int = 10) -> List[Dict[str, Any]]:
        """Get most viewed reports with distinct IP address count"""
        try:
            reports = queryset.filter(action_type='page_view').values(
                'build_number', 'level_name'
            ).annotate(
                view_count=Count('ip_address', distinct=True),  # Count distinct IP addresses
                total_page_views=Count('id'),  # Keep total page views for reference
                unique_viewers=Count('ip_address', distinct=True)  # Same as view_count now
            ).order_by('-view_count')[:limit]

            return [
                {
                    'build_number': report['build_number'],
                    'level_name': report['level_name'],
                    'view_count': report['view_count'],  # Now distinct IP count
                    'total_page_views': report['total_page_views'],  # Total views for reference
                    'unique_viewers': report['unique_viewers'],
                    'report_id': f"{report['build_number']}_{report['level_name']}"
                }
                for report in reports
            ]

        except Exception as e:
            self.logger.warning(f"Error getting most viewed reports: {str(e)}")
            return []

    def _get_peak_usage_patterns(self, queryset) -> Dict[str, Any]:
        """Analyze peak usage patterns by hour and day"""
        try:
            # Peak hours analysis
            hourly_data = queryset.annotate(
                hour=TruncHour('timestamp')
            ).values('hour').annotate(
                activity_count=Count('id')
            ).order_by('-activity_count')[:5]

            # Peak days analysis
            daily_data = queryset.annotate(
                date=TruncDate('timestamp')
            ).values('date').annotate(
                activity_count=Count('id')
            ).order_by('-activity_count')[:7]

            return {
                'peak_hours': [
                    {
                        'hour': data['hour'].strftime('%Y-%m-%d %H:00'),
                        'activity_count': data['activity_count']
                    }
                    for data in hourly_data
                ],
                'peak_days': [
                    {
                        'date': data['date'].isoformat(),
                        'activity_count': data['activity_count']
                    }
                    for data in daily_data
                ]
            }

        except Exception as e:
            self.logger.warning(f"Error getting peak usage patterns: {str(e)}")
            return {'peak_hours': [], 'peak_days': []}

    def _get_top_clicked_elements(self, queryset, limit: int = 5) -> Dict[str, int]:
        """Get top clicked elements from link_click events"""
        try:
            click_data = queryset.filter(
                action_type='link_click',
                action_details__link_type__isnull=False
            ).values('action_details__link_type').annotate(
                click_count=Count('id')
            ).order_by('-click_count')[:limit]

            return {
                data['action_details__link_type']: data['click_count']
                for data in click_data
            }

        except Exception as e:
            self.logger.warning(f"Error getting top clicked elements: {str(e)}")
            return {}

    def _get_popular_sections(self, queryset) -> List[str]:
        """Get popular sections from section_toggle events"""
        try:
            sections = queryset.filter(
                action_type='section_toggle',
                action_details__section_id__isnull=False
            ).values('action_details__section_id').annotate(
                toggle_count=Count('id')
            ).order_by('-toggle_count')[:10]

            return [section['action_details__section_id'] for section in sections]

        except Exception as e:
            self.logger.warning(f"Error getting popular sections: {str(e)}")
            return []

    def _get_common_filters(self, queryset) -> Dict[str, int]:
        """Get common filter usage from filter_apply events"""
        try:
            filters = queryset.filter(
                action_type='filter_apply',
                action_details__filter_type__isnull=False
            ).values('action_details__filter_type').annotate(
                usage_count=Count('id')
            ).order_by('-usage_count')[:10]

            return {
                filter_data['action_details__filter_type']: filter_data['usage_count']
                for filter_data in filters
            }

        except Exception as e:
            self.logger.warning(f"Error getting common filters: {str(e)}")
            return {}

    def _get_filter_activity(self, queryset) -> List[Dict[str, Any]]:
        """Get detailed filter activity with filter types, values and IP addresses"""
        try:
            filter_activity = queryset.filter(
                action_type='filter_apply',
                action_details__filter_type__isnull=False
            ).values(
                'ip_address',
                'action_details__filter_type',
                'action_details__filter_value'
            ).annotate(
                count=Count('id')
            ).order_by('-count')[:10]

            return [
                {
                    'ip_address': activity['ip_address'] or 'N/A',
                    'filter_type': activity['action_details__filter_type'],
                    'filter_value': activity['action_details__filter_value'] or 'N/A',
                    'count': activity['count']
                }
                for activity in filter_activity
            ]

        except Exception as e:
            self.logger.warning(f"Error getting filter activity: {str(e)}")
            return []

    def _analyze_content_type_engagement(self, queryset, content_type: str) -> List[ContentEngagementMetrics]:
        """Analyze engagement for a specific content type"""
        try:
            metrics = []

            # Map content types to action types and detail fields
            content_mapping = {
                'test_name': ('link_click', 'link_type', 'test_name'),
                'note': ('link_click', 'link_type', 'note_id'),
                'section': ('section_toggle', 'section_id', None),
                'filter': ('filter_apply', 'filter_type', None),
                'modal': ('modal_open', 'modal_type', None),
                'button': ('filter_clear', 'button_type', None)
            }

            if content_type not in content_mapping:
                return metrics

            action_type, detail_field, value_filter = content_mapping[content_type]

            # Get engagement data for this content type
            content_data = queryset.filter(action_type=action_type)
            if value_filter:
                content_data = content_data.filter(**{f'action_details__{detail_field}': value_filter})

            # Group by content identifier
            grouped_data = content_data.values(f'action_details__{detail_field}').annotate(
                interaction_count=Count('id'),
                avg_time_spent=Avg('duration', filter=Q(duration__isnull=False))
            )

            total_interactions = content_data.count()

            for data in grouped_data:
                content_id = data[f'action_details__{detail_field}'] or 'unknown'
                interaction_count = data['interaction_count']
                avg_time_spent = data['avg_time_spent'] or 0.0

                # Calculate engagement metrics
                click_through_rate = (interaction_count / total_interactions) if total_interactions > 0 else 0.0
                engagement_score = min(10.0, (interaction_count / 10) + (avg_time_spent / 60))

                metric = ContentEngagementMetrics(
                    content_type=content_type,
                    content_id=str(content_id),
                    engagement_score=engagement_score,
                    click_through_rate=click_through_rate,
                    time_spent=avg_time_spent,
                    user_feedback_implicit={'interaction_count': interaction_count}
                )
                metrics.append(metric)

            return metrics[:20]  # Limit to top 20 items per content type

        except Exception as e:
            self.logger.warning(f"Error analyzing content type engagement for {content_type}: {str(e)}")
            return []

    # ===== Filter Data Methods =====

    def get_available_builds(self, time_range: AnalyticsTimeRange) -> List[Dict[str, str]]:
        """
        Get available build numbers that have analytics data within the specified time range

        Args:
            time_range: The time range to filter builds by

        Returns:
            List of dictionaries with 'build_number' keys, sorted by build number descending
        """
        try:
            # Check cache first
            cache_key = self._generate_cache_key('available_builds', time_range)
            cached_result = safe_cache_get(cache_key)
            if cached_result:
                self.logger.info(f"Cache hit for available builds: {cache_key}")
                return cached_result

            # Query distinct build numbers within the time range
            queryset = ABAReportUserAnalytics.objects.filter(
                timestamp__date__gte=time_range.start_date,
                timestamp__date__lte=time_range.end_date,
                build_number__isnull=False
            ).exclude(build_number='')

            # Get distinct build numbers and order by descending
            build_numbers = list(
                queryset.values_list('build_number', flat=True).distinct().order_by('-build_number')
            )

            # Format as list of dictionaries for template compatibility
            result = [{'build_number': build} for build in build_numbers]

            # Cache the result
            if safe_cache_set(cache_key, result, self.cache_timeout):
                self.logger.info(f"Cached {len(result)} available builds: {cache_key}")

            self.logger.info(f"Found {len(result)} available builds within time range")
            return result

        except Exception as e:
            self.logger.error(f"Error getting available builds: {str(e)}")
            return []

    # ===== Visualization Data Methods =====

    def get_time_series_data(self, time_range: AnalyticsTimeRange, metric: str = 'page_views', filters: Optional[AnalyticsFilter] = None) -> List[Dict[str, Any]]:
        """Get time series data for visualizations"""
        try:
            # Check cache first
            cache_key = self._generate_cache_key('time_series_data', time_range, filters, metric=metric)
            cached_result = safe_cache_get(cache_key)
            if cached_result:
                self.logger.info(f"Cache hit for time series data: {cache_key}")
                return cached_result

            queryset = self._build_filtered_queryset(time_range, filters)

            # Determine grouping based on time range duration
            if time_range.duration_days <= 7:
                # Hourly grouping for week or less
                time_series = queryset.annotate(
                    time_bucket=TruncHour('timestamp')
                ).values('time_bucket').annotate(
                    value=self._get_metric_aggregation(metric)
                ).order_by('time_bucket')
            else:
                # Daily grouping for longer periods
                time_series = queryset.annotate(
                    time_bucket=TruncDate('timestamp')
                ).values('time_bucket').annotate(
                    value=self._get_metric_aggregation(metric)
                ).order_by('time_bucket')

            result = [
                {
                    'timestamp': data['time_bucket'].isoformat(),
                    'value': data['value']
                }
                for data in time_series
            ]

            # Cache the result
            if safe_cache_set(cache_key, result, self.cache_timeout):
                self.logger.info(f"Cached time series data: {cache_key}")

            return result

        except Exception as e:
            self.logger.error(f"Error getting time series data: {str(e)}")
            return []

    def _get_metric_aggregation(self, metric: str):
        """Get the appropriate aggregation for a metric"""
        metric_mappings = {
            'page_views': Count('id', filter=Q(action_type='page_view')),
            'interactions': Count('id', filter=Q(action_type__in=['link_click', 'filter_apply', 'section_toggle', 'modal_open'])),
            'avg_duration': Avg('duration', filter=Q(action_type='page_exit', duration__isnull=False)),
            'unique_sessions': Count('action_details__session_id', distinct=True)
        }
        return metric_mappings.get(metric, Count('id'))
