# This file makes qm_app/urls a Python package
# It imports URL patterns from the modular URL files

from django.urls import path, include
from .deprecated_urls import deprecated_urlpatterns
from .secrets_urls import secrets_urlpatterns
from .aba_api_urls import aba_api_urlpatterns
from .aba_analysis_urls import aba_analysis_urlpatterns
from .aba_report_urls import urlpatterns as aba_report_urlpatterns
from .aba_review_urls import urlpatterns as aba_review_urlpatterns
from .health_urls import health_urlpatterns
from .code_migration_urls import urlpatterns as code_migration_urlpatterns
from .user_management_urls import urlpatterns as user_management_urlpatterns
from .android_urls import urlpatterns as android_urlpatterns
from .client_automation_urls import urlpatterns as client_automation_urlpatterns
from .backup_urls import urlpatterns as backup_urlpatterns
from .aba_consolidation_urls import urlpatterns as aba_consolidation_urlpatterns
from .aba_user_analytics_urls import aba_user_analytics_urlpatterns
from .jira_job_urls import urlpatterns as jira_job_urlpatterns
from .jira_urls import urlpatterns as jira_urlpatterns
from .customer_defect_api_urls import urlpatterns as customer_defect_api_urlpatterns
from .aws_urls import urlpatterns as aws_urlpatterns
from .visual_diff_urls import urlpatterns as visual_diff_urlpatterns
from .downloads_urls import urlpatterns as downloads_urlpatterns
from .github_urls import urlpatterns as github_urlpatterns
from .ready_for_test_api_urls import urlpatterns as ready_for_test_api_urlpatterns
from .etl_urls import etl_urlpatterns
from .jira_activity_api_urls import urlpatterns as jira_activity_api_urlpatterns
from .others_urls import urlpatterns as others_urlpatterns

# Combine all URL patterns
urlpatterns = (
    health_urlpatterns +     # Health check endpoints (highest priority)
    secrets_urlpatterns +    # Secrets and credentials API endpoints
    etl_urlpatterns +        # ETL stored procedure API endpoints
    deprecated_urlpatterns +
    aba_api_urlpatterns +
    aba_analysis_urlpatterns +
    aba_report_urlpatterns +  # ABA Report URLs - already have aba/ prefix in their paths
    aba_review_urlpatterns +  # ABA Review URLs - already have aba/ prefix in their paths
    [path('code-migration/', include(code_migration_urlpatterns))] +  # Code migration URLs
    [path('settings/', include(user_management_urlpatterns))] +  # User management URLs
    [path('android/', include(('qm_app.urls.android_urls', 'android'), namespace='android'))] +  # Android test results URLs
    client_automation_urlpatterns +  # Client automation ETL URLs
    backup_urlpatterns +  # Database backup management URLs
    aba_consolidation_urlpatterns +  # ABA Consolidation analysis URLs
    aba_user_analytics_urlpatterns +  # ABA User Analytics dashboard URLs
    [path('api/jobs/jira/', include(jira_job_urlpatterns))] +  # Jira Job Management API URLs
    [path('api/jira/', include(jira_activity_api_urlpatterns))] +  # Jira Activity Summary API URLs
    [path('api/jira/customer-defects/', include(customer_defect_api_urlpatterns))] +  # Customer Defect API URLs
    [path('api/jira/', include(jira_urlpatterns))] +  # Jira API URLs
    [path('jira/', include(jira_urlpatterns))] +  # Jira Web Interface URLs
    [path('aws/', include(('qm_app.urls.aws_urls', 'aws'), namespace='aws'))] +  # AWS Dashboard & WebSocket views
    [path('api/aws/', include(('qm_app.urls.aws_urls', 'aws'), namespace='aws_api'))] +  # AWS Celery-based API endpoints
    [path('visual-diff/', include(('qm_app.urls.visual_diff_urls', 'visual_diff'), namespace='visual_diff'))] +  # Visual Diff Analysis URLs
    [path('api/jira/rca/', include('qm_app.urls.rca_automation_urls'))] +  # RCA Automation URLs
    [path('api/jira/', include(ready_for_test_api_urlpatterns))] +  # Ready for Test API URLs
    downloads_urlpatterns +  # Downloads management URLs
    github_urlpatterns +  # GitHub API URLs
    others_urlpatterns +  # Others section (Activity Summary, Team Members API)
    [path('', include(('qm_app.urls.tanzu_renewal_urls', 'tanzu_renewal'), namespace='tanzu_renewal'))]  # Tanzu Auto-Renewal URLs
)

# The URLs are now organized as follows:
# - health_urls.py: Health check endpoints (/health/, /healthz/, /ping/, etc.)
# - secrets_urls.py: Secrets and credentials API endpoints (/api/secrets/*)
# - deprecated_urls.py: Legacy/deprecated endpoints like Jenkins, settings
# - aba_api_urls.py: ABA analysis API endpoints (/api/aba/*)
# - aba_analysis_urls.py: ABA analysis web views (/aba/*)
# - aba_report_urls.py: ABA report generation and viewing (/aba/reports/*, /aba/api/generate/)
# - aba_review_urls.py: ABA review analysis and management (/aba/review/*, /aba/review/api/*)
# - code_migration_urls.py: Code migration endpoints (/code-migration/*)
# - user_management_urls.py: User management endpoints (/settings/users/*, /settings/login-attempts/)
# - android_urls.py: Android test results management (/android/*)
# - client_automation_urls.py: Client automation ETL operations (/api/client-automation/*)
# - backup_urls.py: Database backup management (/api/backup/*, /backup/*) - Jenkins scheduled
# - aba_consolidation_urls.py: ABA consolidation analysis (/aba/consolidation/*, /aba/api/consolidation/*)
# - aba_user_analytics_urls.py: ABA user analytics dashboard (/aba/user-analytics/*, /api/aba/user-analytics/*)
