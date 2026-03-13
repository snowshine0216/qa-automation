from typing import Dict, List, Tuple, Union, cast
from collections import defaultdict
from datetime import datetime
import hashlib
import json
from .dao import ETLRow
from .time_utils import time_sort_key, format_time_range
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set

TIME_SPAN_THRESHOLD = 14
RATIO_THRESHOLD = 30.0
CACHE_TTL_SECONDS = 6 * 3600  # 6 hours


def _generate_cache_key(function_name: str, *args, **kwargs) -> str:
    """Generate a consistent cache key based on function name and parameters."""
    key_data = {
        'function': function_name,
        'args': args,
        'kwargs': kwargs
    }
    key_string = json.dumps(key_data, sort_keys=True, default=str)
    key_hash = hashlib.md5(key_string.encode()).hexdigest()
    return f"aba_tests_pattern:{function_name}:{key_hash}"


def _generate_cache_key_with_dict(function_name: str, data_dict_keys: List[str], additional_data: Dict[str, int]) -> str:
    """Generate a cache key based on function name, data keys, and additional data."""
    key_data = {
        'function': function_name,
        'data_keys': sorted(data_dict_keys),  # Use sorted keys instead of full data
        'additional': additional_data
    }
    key_string = json.dumps(key_data, sort_keys=True, default=str)
    key_hash = hashlib.md5(key_string.encode()).hexdigest()
    return f"aba_tests_pattern:{function_name}:{key_hash}"


def compute_qe_unconsolidated_stats(
    unconsolidated_by_qe: Dict[str, List[ETLRow]],
    qe_failed_build_totals: Dict[str, int]
) -> List[Dict[str, object]]:
    # Check cache first
    cache_key = _generate_cache_key_with_dict("compute_qe_unconsolidated_stats", list(unconsolidated_by_qe.keys()), qe_failed_build_totals)
    cached_result = safe_cache_get(cache_key)
    if cached_result is not None:
        return cached_result

    results: List[Dict[str, object]] = []
    for qe, rows in unconsolidated_by_qe.items():
        total_failed_builds = qe_failed_build_totals.get(qe, 0)

        # Calculate distinct unconsolidated build numbers
        distinct_build_numbers = set()
        for row in rows:
            build_number = row.get("build_number")
            if build_number:
                distinct_build_numbers.add(build_number)

        unconsolidated_build_count = len(distinct_build_numbers)
        if total_failed_builds == 1:  # skip QE with only one failed build
            continue
        ratio = (unconsolidated_build_count / total_failed_builds * 100) if total_failed_builds else 0.0

        # Extract start_times for time range calculation
        start_times = [row.get("start_time") for row in rows if row.get("start_time")]
        # Filter out None values and ensure proper typing
        valid_start_times: List[Union[str, datetime]] = [t for t in start_times if t is not None]
        time_range = format_time_range(valid_start_times) if valid_start_times else ("No consolidation data", 0)

        results.append(
            {
                "fullname": qe,
                "unconsolidated_count": unconsolidated_build_count,
                "total_count": total_failed_builds,
                "ratio": ratio,
                "time_range": time_range[0],
                "time_span": time_range[1],
            }
        )
    # Sort by ratio descending
    filtered_results = [r for r in results if r["time_span"] >= TIME_SPAN_THRESHOLD - 6]  # type: ignore
    filtered_results.sort(key=lambda x: x["ratio"], reverse=True)  # type: ignore[index]

    # Cache the result
    safe_cache_set(cache_key, filtered_results, CACHE_TTL_SECONDS)
    return filtered_results


def filter_high_risk(
    stats: List[Dict[str, object]],
    min_count: int = 3,
) -> List[Dict[str, object]]:
    return [
        s for s in stats
        if (int(cast(int, s.get("unconsolidated_count", 0) or 0)) >= min_count
            and float(cast(float, s.get("ratio", 0.0) or 0.0)) >= RATIO_THRESHOLD)
    ]


def weekly_trend(rows: List[ETLRow]) -> Dict[Tuple[int, int], int]:
    """
    Returns counts keyed by (year, week)
    """
    by_week: Dict[Tuple[int, int], int] = defaultdict(int)
    for r in rows:
        created = r.get("created_at")
        if not created:
            continue
        # created_at is string from SQL; rely on DB weekly grouping in reporter to avoid parsing here
    return by_week


def compute_defective_test_stats(product_defect_rows: List[ETLRow]) -> List[Dict[str, object]]:
    """
    Compute statistics for tests with the most Product Defects.
    Returns sorted list by defect count descending.
    Counts distinct defects only, not duplicated defects.
    """
    # Check cache first
    cache_key = _generate_cache_key("compute_defective_test_stats", len(product_defect_rows))
    cached_result = safe_cache_get(cache_key)
    if cached_result is not None:
        return cached_result

    test_defect_counts: Dict[str, int] = defaultdict(int)
    test_details: Dict[str, Dict[str, object]] = {}
    seen_defects: Dict[str, set] = defaultdict(set)  # Track distinct defects per test

    for row in product_defect_rows:
        test_name = (row.get("test_name") or "").strip()
        if not test_name:
            continue

        # Create a unique defect identifier using note_title or build_number + start_time
        defect_id = row.get("note_title") or f"{row.get('build_number')}_{row.get('start_time')}"
        if defect_id and defect_id not in seen_defects[test_name]:
            seen_defects[test_name].add(defect_id)
            test_defect_counts[test_name] += 1

        # Store additional details for the test
        if test_name not in test_details:
            test_details[test_name] = {
                "test_name": test_name,
                "defect_count": 0,
                "qes_involved": set(),
                "build_numbers": set(),
                "start_times": [],
                "note_titles": set(),
            }

        details = test_details[test_name]
        details["defect_count"] = test_defect_counts[test_name]
        if row.get("fullname"):
            details["qes_involved"].add(row.get("fullname"))  # type: ignore
        if row.get("build_number"):
            details["build_numbers"].add(row.get("build_number"))  # type: ignore
        if row.get("start_time"):
            details["start_times"].append(row.get("start_time"))  # type: ignore[arg-type][arg-type]
        if row.get("note_title"):
            details["note_titles"].add(row.get("note_title"))  # type: ignore

    # Convert sets to lists and sort start_times for each test
    results = []
    for test_name, details in test_details.items():
        details["qes_involved"] = sorted(list(details["qes_involved"]))  # type: ignore
        details["build_numbers"] = sorted(list(details["build_numbers"]))  # type: ignore
        details["note_titles"] = list(details["note_titles"])  # type: ignore
        start_times_raw = details.get("start_times", [])
        start_times_list: List[Union[str, datetime]] = cast(List[Union[str, datetime]], [t for t in start_times_raw if t] if isinstance(start_times_raw, list) else [])
        details["start_times"] = sorted(start_times_list, key=time_sort_key)
        details["time_range"] = format_time_range(start_times_list)[0]
        results.append(details)

    # Sort by defect count descending
    results.sort(key=lambda x: x["defect_count"], reverse=True)  # type: ignore

    # Cache the result
    safe_cache_set(cache_key, results, CACHE_TTL_SECONDS)
    return results


def compute_unstable_test_stats_by_qe(unstable_by_qe: Dict[str, List[ETLRow]], qe_totals: Dict[str, int]) -> List[Dict[str, object]]:
    """
    Compute statistics for unstable tests (Others/Automation Defect) grouped by QE.
    Calculate fail ratio (unstable failures / total owned tests) and filter by ratio > 30% AND  time range is >= 2 weeks.
    Returns sorted list by fail ratio descending.
    """
    # Check cache first
    cache_key = _generate_cache_key_with_dict("compute_unstable_test_stats_by_qe", list(unstable_by_qe.keys()), qe_totals)
    cached_result = safe_cache_get(cache_key)
    if cached_result is not None:
        return cached_result

    results = []

    for qe, rows in unstable_by_qe.items():
        if not qe.strip():
            continue

        test_counts: Dict[str, int] = defaultdict(int)
        test_details: Dict[str, Dict[str, object]] = {}

        for row in rows:
            test_name = (row.get("test_name") or "").strip()
            if not test_name:
                continue

            test_counts[test_name] += 1

            if test_name not in test_details:
                test_details[test_name] = {
                    "test_name": test_name,
                    "failure_count": 0,
                    "category_types": set(),
                    "build_numbers": set(),
                    "start_times": [],
                    "note_titles": set(),
                }

            details = test_details[test_name]
            details["failure_count"] = test_counts[test_name]
            if row.get("category_type"):
                details["category_types"].add(row.get("category_type"))  # type: ignore
            if row.get("build_number"):
                details["build_numbers"].add(row.get("build_number"))  # type: ignore
            if row.get("start_time"):
                details["start_times"].append(row.get("start_time"))  # type: ignore
            if row.get("note_title"):
                details["note_titles"].add(row.get("note_title"))  # type: ignore

        # Process test details for this QE
        qe_test_list = []
        total_unstable_count = 0

        for test_name, details in test_details.items():
            details["category_types"] = sorted(list(details["category_types"]))  # type: ignore
            details["build_numbers"] = sorted(list(details["build_numbers"]))  # type: ignore
            details["note_titles"] = list(details["note_titles"])  # type: ignore
            start_times_raw_unstable = details.get("start_times", [])
            start_times_list_unstable: List[Union[str, datetime]] = cast(List[Union[str, datetime]], [t for t in start_times_raw_unstable if t] if isinstance(start_times_raw_unstable, list) else [])
            details["start_times"] = sorted(start_times_list_unstable, key=time_sort_key)
            details["time_range"] = format_time_range(start_times_list_unstable)[0]
            qe_test_list.append(details)
            total_unstable_count += details["failure_count"]  # type: ignore

        # Sort tests by failure count descending
        qe_test_list.sort(key=lambda x: x["failure_count"], reverse=True)  # type: ignore

        # Calculate fail ratio: unstable failures / total owned tests
        total_owned_tests = qe_totals.get(qe, 0)
        fail_ratio = (total_unstable_count / total_owned_tests * 100) if total_owned_tests > 0 else 0.0

        # Calculate time range for failed tests
        all_failed_times = []
        for details in qe_test_list:
            start_times = details.get("start_times", [])
            if isinstance(start_times, list):
                all_failed_times.extend(start_times)

        # Filter out None values and ensure proper typing
        valid_failed_times: List[Union[str, datetime]] = [t for t in all_failed_times if t is not None]
        time_range = format_time_range(valid_failed_times) if valid_failed_times else ("No failed time data", 0)

        results.append({
            "qe_name": qe,
            "total_unstable_count": total_unstable_count,
            "total_owned_tests": total_owned_tests,
            "fail_ratio": fail_ratio,
            "unique_tests_count": len(qe_test_list),
            "unstable_tests": qe_test_list,
            "top_unstable_test": qe_test_list[0] if qe_test_list else None,
            "time_range": time_range[0],
            "time_span": time_range[1],
        })

    # Filter by fail ratio > 30% then sort by fail ratio descending
    filtered_results = [r for r in results if r["fail_ratio"] > RATIO_THRESHOLD and r["time_span"] >= TIME_SPAN_THRESHOLD]
    filtered_results.sort(key=lambda x: x["fail_ratio"], reverse=True)  # type: ignore

    # Cache the result
    safe_cache_set(cache_key, filtered_results, CACHE_TTL_SECONDS)
    return filtered_results
