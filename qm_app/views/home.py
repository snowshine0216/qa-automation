from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from asgiref.sync import sync_to_async
import os
from pathlib import Path

# Only keep the imports we're actually using
from ..services.cache_service.cache_utils import is_redis_available
from .common import (
    async_is_redis_available,
    async_render
)

# Remove all the commented out "backward compatibility" imports that aren't used


def get_latest_report():
    """
    Find the most recent ABA report file
    """
    reports_dir = os.path.join(Path(__file__).resolve().parent.parent.parent, "reports")
    if not os.path.exists(reports_dir):
        return None

    report_files = [f for f in os.listdir(reports_dir) if (f.startswith('test_summary_') or f.startswith('aba_summary_')) and f.endswith('.html')]
    if not report_files:
        return None

    # Sort by file modification time (newest first)
    latest_report = sorted(report_files, key=lambda f: os.path.getmtime(os.path.join(reports_dir, f)), reverse=True)[0]
    return os.path.join(reports_dir, latest_report)


def home(request):
    """
    Home view for the Quality Management Platform.
    Display the main guide page with navigation to the three main functions.
    Public access - no login required.
    """
    # Gather recent reports to show on the home page
    reports_dir = os.path.join(Path(__file__).resolve().parent.parent.parent, "reports")
    recent_reports = []

    if os.path.exists(reports_dir):
        report_files = [f for f in os.listdir(reports_dir) if (f.startswith('test_summary_') or f.startswith('aba_summary_')) and f.endswith('.html')]
        if report_files:
            # Sort by creation/modification time (newest first)
            report_files = sorted(report_files, key=lambda f: os.path.getmtime(os.path.join(reports_dir, f)), reverse=True)

            # Take the 5 most recent reports
            for report_file in report_files[:5]:
                # Extract build number from filename for both old and new formats
                if report_file.startswith('test_summary_'):
                    build_number = report_file.replace('test_summary_', '').split('_')[0] if '_' in report_file else 'Unknown'
                elif report_file.startswith('aba_summary_'):
                    build_number = report_file.replace('aba_summary_', '').split('_')[0] if '_' in report_file else 'Unknown'
                else:
                    build_number = 'Unknown'

                recent_reports.append({
                    'path': os.path.join('reports', report_file),
                    'name': report_file,
                    'build': build_number
                })

    context = {
        'cache_available': is_redis_available(),
        'reports': recent_reports,
        'current_section': 'home'
    }

    return render(request, 'qm_app/home.html', context)


async def dashboard(request):
    """
    Display a dashboard with a summary focused on ABA test analysis.
    """
    # Gather recent reports to show on the dashboard
    reports_dir = os.path.join(Path(__file__).resolve().parent.parent.parent, "reports")
    recent_reports = []

    if os.path.exists(reports_dir):
        report_files = [f for f in os.listdir(reports_dir) if (f.startswith('test_summary_') or f.startswith('aba_summary_')) and f.endswith('.html')]
        if report_files:
            # Sort by creation/modification time (newest first)
            report_files = sorted(report_files, key=lambda f: os.path.getmtime(os.path.join(reports_dir, f)), reverse=True)

            # Take the 5 most recent reports
            for report_file in report_files[:5]:
                # Extract build number from filename for both old and new formats
                if report_file.startswith('test_summary_'):
                    build_number = report_file.replace('test_summary_', '').split('_')[0] if '_' in report_file else 'Unknown'
                elif report_file.startswith('aba_summary_'):
                    build_number = report_file.replace('aba_summary_', '').split('_')[0] if '_' in report_file else 'Unknown'
                else:
                    build_number = 'Unknown'

                recent_reports.append({
                    'path': os.path.join('reports', report_file),
                    'name': report_file,
                    'build': build_number
                })

    context = {
        'cache_available': await async_is_redis_available(),
        'reports': recent_reports
    }

    return await async_render(request, 'qm_app/dashboard.html', context)
