from collections import defaultdict
import json
import os
from pathlib import Path
import sys
from typing import Any, Dict, List
from functools import reduce
import django
import hashlib


sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()
from qm_app.models.aba_models import ABATestAnalysis
from qm_app.utils.helper import get_attr
from qm_app.utils.logger import app_logger as aba_logger
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set

LEVEL_ID_REGRESSION = [8, 67]
LEVEL_ID_ACCEPTANCE = [3, 66]

project_name = "aba_summary"

cache_key_prefix = 'v1'
cache_ttl = 7200


def generate_cache_key(test_analysis_results: List[ABATestAnalysis]) -> str:
    """Generate a cache key based on test analysis results content."""
    test_results_hash = hashlib.md5(
        json.dumps([dict(result) for result in test_analysis_results], sort_keys=True).encode('utf-8')
    ).hexdigest()
    return f"{cache_key_prefix}_aba_categorize_failure_type_by_test_name_{test_results_hash}"


def extract_failure_types(results: List[ABATestAnalysis]) -> List[int]:
    """Extract all non-empty failure types from results."""
    return [
        failure_type for result in results
        if (failure_type := get_attr(result, 'failure_type', '')) != ''
    ]


def calculate_main_failure_type(failure_types: List[int]) -> int:
    """Calculate main failure type based on priority rules."""
    if not failure_types:
        return None

    if 1 in failure_types:
        return 1
    elif 3 in failure_types:
        return 3
    elif len(set(failure_types)) == 1:
        return failure_types[0]
    else:
        return failure_types[0]


def group_by_test_name(test_analysis_results: List[ABATestAnalysis]) -> Dict[str, Dict[str, Any]]:
    """Group test analysis results by test name."""
    # grouped_results = {}
    # for result in test_analysis_results:
    #     test_name = get_attr(result, 'test_name', '')
    #     grouped_results[test_name] = grouped_results.get(test_name, {})
    # return grouped_results
    return reduce(
        lambda acc, result: {
            **acc,
            get_attr(result, 'test_name', ''): acc.get(get_attr(result, 'test_name', ''), {})
        },
        test_analysis_results,
        {}
    )


def categorize_failure_type_by_test_name(test_analysis_results: List[ABATestAnalysis]) -> Dict[str, Dict[str, Any]]:
    """
    Group test analysis results by test name with cache handling
    output is [
        {
            failure_category: {
                'test_name_1': {
                    'linux': [
                        {
                            'lu_category_id': int,
                            'scenario': str,
                            'scenario_groupname': str,
                            ...
                        }
                    ],
                    'win64': [
                        {
                            'lu_category_id': int,
                            'scenario': str,
                            'scenario_groupname': str,
                            ...
                        }
                    ],
                    'macos': [
                        {
                            'lu_category_id': int,
                            'scenario': str,
                            'scenario_groupname': str,
                        }
                }
            }
        },
        {
             failure_category: {
                'test_name_2': {
                    'linux': [
                        {
                            'lu_category_id': int,
                            'scenario': str,
                            'scenario_groupname': str,
                        }
        },
        ...
    ]
    """
    if not test_analysis_results:
        return {}

    # Generate cache key and check cache
    cache_key = generate_cache_key(test_analysis_results)
    cached_result = safe_cache_get(cache_key)

    if cached_result is not None:
        aba_logger.info(f"Cache hit for categorize {len(test_analysis_results)} test analysis results by name")
        return cached_result

    aba_logger.info(f"Cache miss - Categorize {len(test_analysis_results)} test analysis results by name")

    # step 1: group by test name
    grouped_results = group_by_test_name(test_analysis_results)

    failure_type_groups = defaultdict(lambda: defaultdict(list))

    # step 2 calculate main failure type for each test name
    # and update failure_type_groups
    for test_name, test_results in grouped_results.items():
        failure_types = extract_failure_types(test_results)
        main_failure_type = calculate_main_failure_type(failure_types)
        failure_type_groups[main_failure_type][test_name] = test_results

    # step 3: group by os
    for failure_type, test_names in failure_type_groups.items():
        test_name_groups = defaultdict(lambda: defaultdict(list))
        for test_name, test_results in test_names.items():
            for test_result in test_results:
                os = get_attr(test_result, 'os', '')
                test_name_groups[os][test_name].append(test_result)
        failure_type_groups[failure_type] = test_name_groups

    # step 4: group by lu_category_id
    for failure_type, test_name_groups in failure_type_groups.items():
        for test_name, test_results in test_name_groups.items():
            for test_result in test_results:
                lu_category_id = get_attr(test_result, 'lu_category_id', '')
                test_name_groups[test_name][lu_category_id].append(test_result)
        failure_type_groups[failure_type] = test_name_groups

    # Cache and return results
    safe_cache_set(cache_key, failure_type_groups, timeout=cache_ttl)
    aba_logger.info(f"Successfully grouped and cached {len(test_analysis_results)} test analysis results")

    return failure_type_groups
