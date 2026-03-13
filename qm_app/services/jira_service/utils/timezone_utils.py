"""
DEPRECATED: This module is deprecated. Import from qm_app.utils.timezone_utils instead.

This shim exists for backward compatibility and will be removed in a future release.

Migration Guide:
    # Before (deprecated):
    from qm_app.services.jira_service.utils.timezone_utils import (
        get_day_bounds_in_timezone,
        get_today_utc_range,
        convert_to_jql_date,
        is_valid_iana_timezone
    )

    # After (recommended):
    from qm_app.utils.timezone_utils import (
        get_day_bounds_in_timezone,
        get_today_utc_range,
        convert_to_date_string,  # Renamed from convert_to_jql_date
        is_valid_iana_timezone
    )

    # Note: convert_to_jql_date is still available as an alias for backward compatibility
"""
import warnings

warnings.warn(
    "qm_app.services.jira_service.utils.timezone_utils is deprecated. "
    "Import from qm_app.utils.timezone_utils instead.",
    DeprecationWarning,
    stacklevel=2
)

# Re-export all functions from consolidated module
from qm_app.utils.timezone_utils import (
    get_day_bounds_in_timezone,
    get_today_bounds_in_timezone,
    get_today_utc_range,
    convert_to_date_string as convert_to_jql_date,  # Alias for backward compat
    is_valid_iana_timezone,
    normalize_datetime_for_comparison,
)

__all__ = [
    'get_day_bounds_in_timezone',
    'get_today_bounds_in_timezone',
    'get_today_utc_range',
    'convert_to_jql_date',
    'is_valid_iana_timezone',
    'normalize_datetime_for_comparison',
]
