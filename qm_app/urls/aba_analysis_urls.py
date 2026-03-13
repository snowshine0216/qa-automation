from django.urls import path
from qm_app.views import aba_analysis
from qm_app.views.home import home


# ABA Test Analysis Web View URL patterns
aba_analysis_urlpatterns = [
    # Web views - Use home page as dashboard with guide to three main functions
    path('', home, name='dashboard'),

    # ABA Test Analysis Web Views
    path('aba/test-analysis/', aba_analysis.aba_test_analysis, name='aba_test_analysis'),

    # Fix view-report paths to handle both /aba/ and /qm/aba/ prefixes
    path('aba/view-report/', aba_analysis.view_report, name='aba_view_report'),
    path('qm/aba/view-report/', aba_analysis.view_report, name='qm_aba_view_report'),

    path('aba/get-builds/', aba_analysis.get_builds, name='aba_get_builds'),
    path('aba/run-analysis-workflow/', aba_analysis.run_analysis_workflow, name='aba_run_analysis_workflow'),
    path('aba/call-api/', aba_analysis.call_api_endpoint, name='aba_call_api'),
]
