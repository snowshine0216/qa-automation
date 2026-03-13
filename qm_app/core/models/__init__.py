"""
Core Data Models

Shared dataclasses and models used across multiple services.
"""

from .progress import ProgressStage, ProgressUpdate

__all__ = [
    'ProgressStage',
    'ProgressUpdate',
]
