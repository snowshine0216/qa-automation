from django.urls import path
from qm_app.views import aba_review_views


# ABA Review URL patterns
urlpatterns = [
    # Main ABA Review page
    path('aba/review/', aba_review_views.aba_review_home, name='aba_review_home'),

    # ABA Review detail for specific build
    path('aba/review/<str:build_number>/', aba_review_views.aba_review_detail, name='aba_review_detail'),

    # API endpoints for ABA Review
    path('aba/review/api/generate/', aba_review_views.generate_aba_review_api, name='aba_review_generate_api'),
    path('aba/review/api/builds/', aba_review_views.get_build_list_api, name='aba_review_builds_api'),

    # API endpoints for test reason management
    path('aba/review/api/reason/update/', aba_review_views.update_test_reason_api, name='aba_review_update_reason_api'),
    path('aba/review/api/reason/<int:record_id>/', aba_review_views.get_test_reason_api, name='aba_review_get_reason_api'),
]
