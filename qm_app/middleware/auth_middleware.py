from django.shortcuts import redirect
from django.urls import reverse
from django.contrib import messages
from django.http import HttpResponseForbidden  # noqa: F401 imported for potential future use
from qm_app.models.user_models import UserProfile, LoginAttempt
import logging

logger = logging.getLogger(__name__)


def get_client_ip(request):
    """Get client IP address from request"""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip


class RoleBasedAccessMiddleware:
    """Middleware to control access based on user roles"""

    def __init__(self, get_response):
        self.get_response = get_response

        # URLs that require admin role (even when authenticated)
        self.admin_required_urls = [
            '/aba/test-analysis/',
            '/qm/aba/test-analysis/',
            '/api/aba/',  # All ABA API endpoints for analysis
        ]

        # URLs that require authentication but accessible to all authenticated users
        self.auth_required_urls = [
            '/settings/',  # Settings management - admin only
        ]

        # URLs that are completely public (no authentication required)
        self.public_urls = [
            '/',  # Home page/Dashboard
            '/accounts/login/',
            '/accounts/logout/',
            '/admin/',
            '/static/',
            '/media/',
            '/aba/reports/',  # ABA Reports - public
            '/aba/view-report/',  # ABA Report viewing - public
            '/aba/api/generate/',  # ABA Report generation - public
            '/qm/aba/reports/',  # ABA Reports with /qm/ prefix - public
            '/qm/aba/view-report/',  # ABA Report viewing with /qm/ prefix - public
            '/qm/aba/api/generate/',  # ABA Report generation with /qm/ prefix - public
            '/code-migration/',  # Code Migration - public
            '/qm/code-migration/',  # Code Migration with /qm/ prefix - public
            '/downloads/',  # Downloads page - public
            '/api/downloads/',  # Downloads API endpoints - public (upload/list/download)
            '/health/',  # Health checks
            '/healthz/',
            '/ping/',
            # Public ABA ETL endpoints (no auth required)
            '/api/aba/etl/generate-analysis-table',
            '/api/aba/etl/table-statistics',
        ]

    def __call__(self, request):
        # Check if URL is public (no authentication required)
        if self._is_public_url(request.path):
            response = self.get_response(request)
            return response

        # Check if URL requires admin access
        if self._requires_admin_access(request.path):
            # Admin-only URLs require authentication AND admin role
            if not request.user.is_authenticated:
                return redirect(f"{reverse('login')}?next={request.path}")

            # Check admin role
            try:
                profile = request.user.profile
            except UserProfile.DoesNotExist:
                profile = UserProfile.objects.create(
                    user=request.user,
                    role='admin' if request.user.username == 'admin' else 'guest'
                )

            if not profile.can_access_aba_analysis():
                messages.error(request, 'You do not have permission to access this page. Admin role required.')
                return redirect('dashboard')

        # Check if URL requires authentication (settings, etc.)
        elif self._requires_auth(request.path):
            if not request.user.is_authenticated:
                return redirect(f"{reverse('login')}?next={request.path}")

            # Create profile if doesn't exist
            try:
                profile = request.user.profile
            except UserProfile.DoesNotExist:
                profile = UserProfile.objects.create(
                    user=request.user,
                    role='admin' if request.user.username == 'admin' else 'guest'
                )

            # Check if settings access requires admin role
            if request.path.startswith('/settings/'):
                if not profile.can_manage_users():
                    messages.error(request, 'You do not have permission to access settings. Admin role required.')
                    return redirect('dashboard')

        response = self.get_response(request)
        return response

    def _is_public_url(self, path):
        """Check if path is publicly accessible without authentication"""
        # Root path is always public (home/dashboard)
        if path == '/' or path == '':
            return True

        for public_url in self.public_urls:
            if path.startswith(public_url):
                return True
        return False

    def _requires_admin_access(self, path):
        """Check if path requires admin access"""
        for admin_url in self.admin_required_urls:
            if path.startswith(admin_url):
                return True
        return False

    def _requires_auth(self, path):
        """Check if path requires authentication (but not necessarily admin)"""
        for auth_url in self.auth_required_urls:
            if path.startswith(auth_url):
                return True
        return False


class LoginTrackingMiddleware:
    """Middleware to track login attempts"""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        # Track login attempts
        if request.path == '/accounts/login/' and request.method == 'POST':
            username = request.POST.get('username', '')
            ip_address = get_client_ip(request)
            user_agent = request.META.get('HTTP_USER_AGENT', '')

            # Determine if login was successful
            success = hasattr(request, 'user') and request.user.is_authenticated

            try:
                LoginAttempt.objects.create(
                    username=username,
                    ip_address=ip_address,
                    success=success,
                    user_agent=user_agent
                )
            except Exception as e:
                logger.error(f"Failed to log login attempt: {e}")

        return response
