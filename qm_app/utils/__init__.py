"""
Utility functions and modules for the QM app.
"""

# Utils package initialization
from qm_app.utils.timezone_utils import (
    # Core timezone functions (from Jira utils)
    get_day_bounds_in_timezone,
    get_today_bounds_in_timezone,
    get_today_utc_range,
    convert_to_date_string,
    convert_to_jql_date,  # Backward compatibility alias
    is_valid_iana_timezone,
    normalize_datetime_for_comparison,
    # NEW: Time Range UTC Conversion
    convert_time_range_to_utc,
    # Existing functions (from shared utils)
    get_today_by_current_time_utc_range,
    get_today_date,
    make_aware_if_naive,
    safe_date_handling,
    prepare_datetime_for_db,
    # Constants
    DEFAULT_TIMEZONE,
)

__all__ = [
    # Core timezone functions
    'get_day_bounds_in_timezone',
    'get_today_bounds_in_timezone',
    'get_today_utc_range',
    'convert_to_date_string',
    'convert_to_jql_date',
    'is_valid_iana_timezone',
    'normalize_datetime_for_comparison',
    # NEW: Time Range UTC Conversion
    'convert_time_range_to_utc',
    # Existing functions
    'get_today_by_current_time_utc_range',
    'get_today_date',
    'make_aware_if_naive',
    'safe_date_handling',
    'prepare_datetime_for_db',
    # Constants
    'DEFAULT_TIMEZONE',
]
