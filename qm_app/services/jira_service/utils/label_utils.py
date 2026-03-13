# qm_app/services/jira_service/utils/label_utils.py
"""
Utility functions for Jira label operations.

Provides helper functions for parsing and validating Jira labels.
"""

import re
from typing import List, Optional


def parse_labels(labels_str: Optional[str]) -> List[str]:
    """
    Parse comma-separated labels string into a list of validated labels.

    Args:
        labels_str: Comma-separated labels string (e.g., "label1, label2, label3")

    Returns:
        List of validated label strings

    Example:
        parse_labels("xuyin_q1_rca, high_priority") -> ["xuyin_q1_rca", "high_priority"]
        parse_labels("a,,b") -> ["a", "b"]  # Empty labels ignored
        parse_labels(" a , b ") -> ["a", "b"]  # Whitespace trimmed
        parse_labels(None) -> []
        parse_labels("") -> []
    """
    if not labels_str:
        return []

    labels = []
    for label in labels_str.split(','):
        label = label.strip()
        if label:  # Ignore empty labels
            labels.append(label)
    return labels


def validate_single_label(label: str) -> bool:
    """
    Validate a single label format: alphanumeric, underscore, hyphen only.

    Args:
        label: Label string to validate

    Returns:
        True if valid, False otherwise

    Example:
        validate_single_label("xuyin_q1_rca") -> True
        validate_single_label("rca-2026-q1") -> True
        validate_single_label("my label") -> False  # Contains space
        validate_single_label("label@#$") -> False  # Contains special chars
    """
    return bool(re.match(r'^[a-zA-Z0-9_\-]+$', label))


def validate_labels(labels_str: Optional[str]) -> tuple[List[str], List[str]]:
    """
    Parse and validate labels, returning valid and invalid labels separately.

    Args:
        labels_str: Comma-separated labels string

    Returns:
        Tuple of (valid_labels, invalid_labels)

    Example:
        validate_labels("valid_label, my label") -> (["valid_label"], ["my label"])
    """
    if not labels_str:
        return [], []

    labels = parse_labels(labels_str)
    valid_labels = []
    invalid_labels = []

    for label in labels:
        if validate_single_label(label):
            valid_labels.append(label)
        else:
            invalid_labels.append(label)

    return valid_labels, invalid_labels
