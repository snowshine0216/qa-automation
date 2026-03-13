"""
Jira Views for the web interface.
"""

from django.shortcuts import render
from django.views import View
from django.http import JsonResponse
from qm_app.services.jira_service.jira_service import JiraService
from qm_app.utils.logger import app_logger as logger


class JiraHomeView(View):
    """
    Main Jira Test Set Copy page.
    """

    def get(self, request):
        """Render the Jira home page."""
        context = {
            'current_section': 'jira',
            'page_title': 'Jira Test Set Copy'
        }
        return render(request, 'jira/jira_home.html', context)


class JiraProjectsView(View):
    """
    API endpoint to get available projects.
    """

    def get(self, request):
        """Get list of available projects."""
        try:
            jira_service = JiraService()
            projects = jira_service.get_projects()

            # Projects are already formatted as list of dicts with 'key' and 'name'
            return JsonResponse(projects, safe=False)

        except Exception as e:
            logger.error(f"Error getting projects: {str(e)}")
            return JsonResponse({'error': str(e)}, status=500)


class JiraSprintsView(View):
    """
    API endpoint to get available sprints.
    """

    def get(self, request):
        """Get list of available sprints."""
        try:
            jira_service = JiraService()
            sprints = jira_service.get_sprints()

            # Sprints are already formatted as list of dicts with 'id' and 'name'
            return JsonResponse(sprints, safe=False)

        except Exception as e:
            logger.error(f"Error getting sprints: {str(e)}")
            return JsonResponse({'error': str(e)}, status=500)


class JiraVersionsView(View):
    """
    API endpoint to get available versions/releases.
    """

    def get(self, request):
        """Get list of available versions."""
        try:
            jira_service = JiraService()
            versions = jira_service.get_versions()

            # Versions are already formatted as list of dicts with 'id' and 'name'
            return JsonResponse(versions, safe=False)

        except Exception as e:
            logger.error(f"Error getting versions: {str(e)}")
            return JsonResponse({'error': str(e)}, status=500)


class CustomerDefectView(View):
    """
    Main Customer Defect Analysis page.
    """

    # Version for cache busting - update this when JS/CSS changes
    STATIC_VERSION = '1.0.1'

    def get(self, request):
        """Render the Customer Defect Analysis page."""
        context = {
            'current_section': 'jira',
            'page_title': 'Customer Defect Analysis',
            'static_version': self.STATIC_VERSION
        }
        return render(request, 'jira/customer_defects.html', context)


class ReadyForTestView(View):
    """
    Ready for Test Defect Monitor page.
    """

    def get(self, request):
        """Render the Ready for Test page."""
        context = {
            'current_section': 'jira',
            'page_title': 'Ready for Test Defects'
        }
        return render(request, 'jira/ready_for_test.html', context)
