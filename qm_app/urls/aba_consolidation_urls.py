from django.urls import path
from qm_app.views import aba_consolidation_views


# ABA Consolidation URL patterns
urlpatterns = [
    # Web view for ABA Consolidation analysis
    path('aba/consolidation/', aba_consolidation_views.aba_consolidation_home, name='aba_consolidation_home'),

    # API endpoint for ABA Consolidation data
    path('aba/api/consolidation/', aba_consolidation_views.aba_consolidation_api, name='aba_consolidation_api'),
]
