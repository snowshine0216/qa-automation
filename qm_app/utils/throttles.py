"""
Custom DRF Throttle Classes for Activity Summary APIs.

These throttles protect the GitHub/Jira Activity Summary endpoints from:
- Aggressive polling (GET endpoints)
- Task creation spam (POST endpoints)

Usage:
    from qm_app.utils.throttles import (
        ActivitySummaryStartThrottle,
        ActivitySummaryPollingThrottle
    )

    @api_view(['POST'])
    @throttle_classes([ActivitySummaryStartThrottle])
    def start_activity_summary(request):

        ...


Design Reference:
    - qm_app/services/github_service/docs/github_activity_summary/07_RATE_LIMITING_FIX_PLAN.md
    - qm_app/services/jira_service/docs/jira_activity_summary/05_API_IMPLEMENTATION_TDD_PLAN.md Section 1.4
"""

from rest_framework.throttling import SimpleRateThrottle


class ActivitySummaryStartThrottle(SimpleRateThrottle):
    """
    Throttle for POST requests to start activity summary tasks.

    More restrictive since each request spawns a Celery task.
    Default: 10 requests per minute per IP.

    Configure in settings.py:
        REST_FRAMEWORK = {
            'DEFAULT_THROTTLE_RATES': {
                'activity_summary_start': '10/min',
            }
        }
    """
    scope = 'activity_summary_start'

    def get_cache_key(self, request, view):
        return self.cache_format % {
            'scope': self.scope,
            'ident': self.get_ident(request)
        }


class ActivitySummaryPollingThrottle(SimpleRateThrottle):
    """
    Throttle for GET polling requests.

    More lenient to allow reasonable polling intervals.
    Default: 60 requests per minute per IP (1 request/second).

    Configure in settings.py:
        REST_FRAMEWORK = {
            'DEFAULT_THROTTLE_RATES': {
                'activity_summary_polling': '60/min',
            }
        }
    """
    scope = 'activity_summary_polling'

    def get_cache_key(self, request, view):
        return self.cache_format % {
            'scope': self.scope,
            'ident': self.get_ident(request)
        }
