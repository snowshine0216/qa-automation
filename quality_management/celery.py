"""
Celery configuration for Quality Management System.
"""

# Standard library
import os

# Third-party
from celery import Celery

# Set the default Django settings module for the 'celery' program.
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

app = Celery('quality_management')

# Using a string here means the worker doesn't have to serialize
# the configuration object to child processes.
# - namespace='CELERY' means all celery-related configuration keys
#   should have a `CELERY_` prefix.
app.config_from_object('django.conf:settings', namespace='CELERY')

# Load task modules from all registered Django apps.
# autodiscover_tasks() looks for tasks.py in each INSTALLED_APP.
# For apps using tasks/ package structure, we must explicitly include them.
app.autodiscover_tasks()

# Explicitly register task modules from packages (not auto-discovered)
# These modules use package structure: qm_app/tasks/__init__.py
app.autodiscover_tasks([
    'qm_app.tasks.aba_tasks',
    'qm_app.tasks.github_activity_tasks',
    'qm_app.tasks.jira_activity_tasks',
    'qm_app.tasks.jira_copy_tasks',
    'qm_app.tasks.etl_tasks',
])


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Debug task for testing Celery setup."""
    print(f'Request: {self.request!r}')
