"""
Database Backup Management URL Configuration
"""

from django.urls import path
from qm_app.views import backup_views

app_name = 'backup'

urlpatterns = [
    # API endpoints
    path('api/backup/create/', backup_views.create_backup, name='create_backup'),
    path('api/backup/list/', backup_views.list_backups, name='list_backups'),
    path('api/backup/status/', backup_views.backup_status, name='backup_status'),
    path('api/backup/cleanup/', backup_views.cleanup_backups, name='cleanup_backups'),
    path('api/backup/delete/<str:filename>/', backup_views.delete_backup, name='delete_backup'),
    path('api/backup/download/<str:filename>/', backup_views.download_backup, name='download_backup'),

    # Web interface (optional)
    path('backup/manage/', backup_views.BackupManagementView.as_view(), name='backup_management'),
]
