"""
URL Configuration for Android test results management.

These URLs handle Android test results viewing, syncing, and management operations.
"""

from django.urls import path
from qm_app.views import android_result

urlpatterns = [
    # Android test results management - main page with KPIs
    path('', android_result.android_main, name='android_main'),
    # Android test results details - tabbed view
    path('details/', android_result.android_details, name='android_details'),
]
