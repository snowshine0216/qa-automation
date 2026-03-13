"""
URL configuration for downloads management
"""

from django.urls import path
from qm_app.views.download_views import downloads_view

urlpatterns = [
    # Downloads page
    path('downloads/', downloads_view.downloads_page, name='downloads_page'),

    # API endpoints
    path('api/downloads/list/', downloads_view.list_downloads, name='api_downloads_list'),
    path('api/downloads/file/<str:filename>', downloads_view.download_file, name='api_downloads_file'),
    path('api/downloads/upload/', downloads_view.upload_file, name='api_downloads_upload'),
    path('api/downloads/delete/<str:filename>', downloads_view.delete_file, name='api_downloads_delete'),
]
