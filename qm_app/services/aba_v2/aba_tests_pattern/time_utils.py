from typing import Iterable, List, Dict, Tuple, Union
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


def parse_start_time(start_time_str: Union[str, datetime]) -> datetime:
    """
    Parse start_time string into a datetime object.
    Handles various timestamp formats from the database.
    """
    if not start_time_str:
        return datetime.min

    # If it's already a datetime object, return it directly
    if isinstance(start_time_str, datetime):
        return start_time_str

    try:
        # Try common timestamp formats
        formats = [
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%dT%H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%SZ",
            "%Y-%m-%dT%H:%M:%S.%fZ",
        ]

        for fmt in formats:
            try:
                return datetime.strptime(start_time_str, fmt)
            except ValueError:
                continue

        # If all formats fail, try parsing as ISO format
        return datetime.fromisoformat(start_time_str.replace('Z', '+00:00'))

    except Exception as e:
        logger.warning(f"Failed to parse start_time '{start_time_str}': {e}")
        return datetime.min


def time_sort_key(start_time_str: Union[str, datetime]) -> datetime:
    """
    Generate a sort key from start_time string for chronological ordering.
    """
    return parse_start_time(start_time_str)


def get_week_start(dt: datetime) -> datetime:
    """
    Get the start of the week (Monday) for a given datetime.
    """
    days_since_monday = dt.weekday()
    return dt - timedelta(days=days_since_monday, hours=dt.hour, minutes=dt.minute,
                          seconds=dt.second, microseconds=dt.microsecond)


def consecutive_time_gap_length(sorted_start_times: Iterable[Union[str, datetime]]) -> int:
    """
    Calculate the longest consecutive "no-update" streak by analyzing
    chronologically sorted start_times. Returns the count of consecutive
    records in the longest streak.
    """
    if not sorted_start_times:
        return 0

    times = [parse_start_time(t) for t in sorted_start_times if t]
    if not times:
        return 0

    # Sort chronologically
    times.sort()

    if len(times) == 1:
        return 1

    longest = 1
    current = 1

    # Look for consecutive records (within reasonable time windows)
    # Define "consecutive" as records within the same week or adjacent weeks
    for i in range(1, len(times)):
        prev_week = get_week_start(times[i - 1])
        curr_week = get_week_start(times[i])

        # If within the same week or next week, consider consecutive
        week_diff = (curr_week - prev_week).days // 7
        if week_diff <= 1:  # Same week or next week
            current += 1
        else:
            current = 1

        longest = max(longest, current)

    return longest


def group_by_week(start_times: List[Union[str, datetime]]) -> Dict[str, int]:
    """
    Group start_times by week and return counts per week.
    Returns dict with week start date as key (YYYY-MM-DD format) and count as value.
    """
    week_counts: Dict[str, int] = {}

    for start_time_str in start_times:
        if not start_time_str:
            continue

        dt = parse_start_time(start_time_str)
        if dt == datetime.min:
            continue

        week_start = get_week_start(dt)
        week_key = week_start.strftime('%Y-%m-%d')
        week_counts[week_key] = week_counts.get(week_key, 0) + 1

    return week_counts


def get_recent_weeks(start_times: List[Union[str, datetime]], weeks_count: int = 4) -> List[str]:
    """
    Get the most recent N weeks from the start_times data.
    Returns list of week start dates in YYYY-MM-DD format, sorted chronologically.
    """
    if not start_times:
        return []

    # Get all unique weeks
    week_counts = group_by_week(start_times)
    if not week_counts:
        return []

    # Sort weeks chronologically and take the most recent
    sorted_weeks = sorted(week_counts.keys())
    return sorted_weeks[-weeks_count:] if len(sorted_weeks) >= weeks_count else sorted_weeks


def format_time_range(start_times: List[Union[str, datetime]]) -> Tuple[str, int]:
    """
    Format a time range string showing the earliest and latest start_times.
    """
    if not start_times:
        return "No data", 0

    valid_times = [parse_start_time(t) for t in start_times if t and parse_start_time(t) != datetime.min]
    if not valid_times:
        return "No valid times", 0

    valid_times.sort()
    earliest = valid_times[0]
    latest = valid_times[-1]
    time_span = latest - earliest

    if earliest == latest:
        return earliest.strftime('%Y-%m-%d'), time_span.days
    else:
        return f"{earliest.strftime('%Y-%m-%d')} to {latest.strftime('%Y-%m-%d')}", time_span.days
