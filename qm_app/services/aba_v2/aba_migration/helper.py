
from typing import Dict, Set


def track_build_numbers(row_dict: Dict, successful_identifiers: Set) -> None:
    """Track build numbers from successful operations.

    Args:
        row_dict: Dictionary containing row data
        successful_identifiers: Set to add successful build numbers to
    """
    if 'build_number' in row_dict and row_dict['build_number']:
        successful_identifiers.add(str(row_dict['build_number']))
