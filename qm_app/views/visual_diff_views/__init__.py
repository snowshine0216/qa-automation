"""
Visual Diff Analysis Views
Django implementation with WebSocket support for real-time analysis progress
"""

from .views import visual_diff_dashboard, visual_diff_reports, VisualDiffAnalysisView
from .image_proxy import ImageProxyView

__all__ = ['visual_diff_dashboard', 'visual_diff_reports', 'VisualDiffAnalysisView', 'ImageProxyView']
