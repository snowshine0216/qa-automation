"""
Visual Diff Analyzer Service Package
Intelligent visual difference analysis for automated UI test reports
"""

from .data_model import (
    ReportType,
    JobInfo,
    TestCase,
    JenkinsCredentials
)
from .page_scraper.page_analyzer import PageAnalyzer
from .page_scraper.web_scraper import VisualDiffWebScraper

__all__ = [
    # Data Models
    'ReportType',
    'JobInfo',
    'TestCase',
    'JenkinsCredentials',
    # Services
    'PageAnalyzer',
    'VisualDiffWebScraper',
]
