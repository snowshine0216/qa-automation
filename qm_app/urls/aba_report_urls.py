from django.urls import path
from qm_app.views.aba_report_views import (
    aba_report_view,
    aba_report_list_view,
    generate_aba_report_api
)

# ABA Report URL patterns
urlpatterns = [
    # List all available reports for a build
    path('aba/reports/<str:build_number>/', aba_report_list_view, name='aba_report_list'),

    # View specific report by build and level
    path('aba/reports/<str:build_number>/<int:level_id>/', aba_report_view, name='aba_report_detail'),

    # API endpoint to generate reports programmatically
    path('aba/api/generate/', generate_aba_report_api, name='aba_generate_report_api'),
]
