import os
import sys
import django
from pathlib import Path
from typing import Dict, List, Mapping, Optional, TypedDict
import hashlib
import json

# Add the project root to Python path
project_root = Path(__file__).resolve().parent.parent.parent.parent.parent
sys.path.insert(0, str(project_root))

# Configure Django settings
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

# Initialize Django
django.setup()

from django.db import connection
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set


class ETLRow(TypedDict, total=False):
    id: int
    test_id: Optional[int]
    test_result_id: Optional[int]
    fullname: Optional[str]
    email: Optional[str]
    team_name: Optional[str]
    test_name: Optional[str]
    original_concatenated_notes: Optional[str]
    individual_note_id: Optional[str]
    build_number: Optional[str]
    note_title: Optional[str]
    category_id: Optional[int]
    category_type: Optional[str]
    created_at: Optional[str]
    start_time: Optional[str]


ETL_TABLE = "qm_app_aba_etl_table"
CACHE_TTL = 5 * 60  # 5 minutes in seconds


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


def fetch_all_rows(limit: Optional[int] = None) -> List[ETLRow]:
    cache_key = _generate_cache_key('fetch_all_rows', limit)

    # Try to get from cache first
    cached_result = safe_cache_get(cache_key)
    if cached_result is not None:
        return cached_result

    # If not in cache, fetch from database
    sql = f"SELECT id, test_id, test_result_id, fullname, email, team_name, test_name, original_concatenated_notes, individual_note_id, build_number, note_title, category_id, category_type, created_at, start_time FROM {ETL_TABLE}"
    if limit:
        sql += f" LIMIT {int(limit)}"
    with connection.cursor() as cursor:
        cursor.execute(sql)
        cols = [c[0] for c in cursor.description]
        rows = cursor.fetchall()

    result = [ETLRow(**dict(zip(cols, r))) for r in rows]

    # Cache the result
    safe_cache_set(cache_key, result, CACHE_TTL)

    return result


def fetch_unconsolidated_rows() -> List[ETLRow]:
    cache_key = _generate_cache_key('fetch_unconsolidated_rows')

    # Try to get from cache first
    cached_result = safe_cache_get(cache_key)
    if cached_result is not None:
        return cached_result

    # If not in cache, fetch from database
    sql = f"""
        SELECT id, test_id, test_result_id, fullname, email, team_name, test_name,
               original_concatenated_notes, individual_note_id, build_number, note_title,
               category_id, category_type, created_at, start_time
        FROM {ETL_TABLE}
        WHERE individual_note_id IS NULL
    """
    with connection.cursor() as cursor:
        cursor.execute(sql)
        cols = [c[0] for c in cursor.description]
        rows = cursor.fetchall()

    result = [ETLRow(**dict(zip(cols, r))) for r in rows]

    # Cache the result
    safe_cache_set(cache_key, result, CACHE_TTL)

    return result


def fetch_qe_totals() -> Mapping[str, int]:
    cache_key = _generate_cache_key('fetch_qe_totals')

    # Try to get from cache first
    cached_result = safe_cache_get(cache_key)
    if cached_result is not None:
        return cached_result

    # If not in cache, fetch from database
    sql = f"""
        SELECT COALESCE(fullname, '') AS fullname, COUNT(*) AS total
        FROM {ETL_TABLE}
        GROUP BY COALESCE(fullname, '')
    """
    with connection.cursor() as cursor:
        cursor.execute(sql)
        rows = cursor.fetchall()

    result = {r[0] or "": int(r[1]) for r in rows}

    # Cache the result
    safe_cache_set(cache_key, result, CACHE_TTL)

    return result


def fetch_unconsolidated_by_qe() -> Mapping[str, List[ETLRow]]:
    cache_key = _generate_cache_key('fetch_unconsolidated_by_qe')

    # Try to get from cache first
    cached_result = safe_cache_get(cache_key)
    if cached_result is not None:
        return cached_result

    # If not in cache, fetch from database
    sql = f"""
        SELECT id, test_id, test_result_id, fullname, email, team_name, test_name,
               original_concatenated_notes, individual_note_id, build_number, note_title,
               category_id, category_type, created_at, start_time
        FROM {ETL_TABLE}
        WHERE individual_note_id IS NULL
    """
    by_qe: Dict[str, List[ETLRow]] = {}
    with connection.cursor() as cursor:
        cursor.execute(sql)
        cols = [c[0] for c in cursor.description]
        for r in cursor.fetchall():
            row = ETLRow(**dict(zip(cols, r)))
            key = (row.get("fullname") or "").strip()
            by_qe.setdefault(key, []).append(row)

    result = by_qe

    # Cache the result
    safe_cache_set(cache_key, result, CACHE_TTL)

    return result


def fetch_product_defect_tests() -> List[ETLRow]:
    """Fetch all test records with Product Defect category type."""
    cache_key = _generate_cache_key('fetch_product_defect_tests1')

    # Try to get from cache first
    cached_result = safe_cache_get(cache_key)
    if cached_result is not None:
        return cached_result

    # If not in cache, fetch from database
    sql = f"""
        SELECT id, test_id, test_result_id, fullname, email, team_name, test_name,
               original_concatenated_notes, individual_note_id, build_number, note_title,
               category_id, category_type, created_at, start_time
        FROM {ETL_TABLE}
        WHERE category_type = 'Product Defect'
    """
    with connection.cursor() as cursor:
        cursor.execute(sql)
        cols = [c[0] for c in cursor.description]
        rows = cursor.fetchall()

    result = [ETLRow(**dict(zip(cols, r))) for r in rows]

    # Cache the result
    safe_cache_set(cache_key, result, CACHE_TTL)

    return result


def fetch_unstable_tests_by_qe() -> Mapping[str, List[ETLRow]]:
    """Fetch test records with Others/Automation Defect category types grouped by QE."""
    cache_key = _generate_cache_key('fetch_unstable_tests_by_qe1')

    # Try to get from cache first
    cached_result = safe_cache_get(cache_key)
    if cached_result is not None:
        return cached_result

    # If not in cache, fetch from database
    sql = f"""
        SELECT id, test_id, test_result_id, fullname, email, team_name, test_name,
               original_concatenated_notes, individual_note_id, build_number, note_title,
               category_id, category_type, created_at, start_time
        FROM {ETL_TABLE}
        WHERE category_type IN ('Others', 'Automation Defect')
    """
    by_qe: Dict[str, List[ETLRow]] = {}
    with connection.cursor() as cursor:
        cursor.execute(sql)
        cols = [c[0] for c in cursor.description]
        for r in cursor.fetchall():
            row = ETLRow(**dict(zip(cols, r)))
            key = (row.get("fullname") or "").strip()
            by_qe.setdefault(key, []).append(row)

    result = by_qe

    # Cache the result
    safe_cache_set(cache_key, result, CACHE_TTL)

    return result


def fetch_test_defect_counts() -> Mapping[str, int]:
    """Get count of Product Defects per test name."""
    cache_key = _generate_cache_key('fetch_test_defect_counts')

    # Try to get from cache first
    cached_result = safe_cache_get(cache_key)
    if cached_result is not None:
        return cached_result

    # If not in cache, fetch from database
    sql = f"""
        SELECT COALESCE(test_name, '') AS test_name, COUNT(*) AS defect_count
        FROM {ETL_TABLE}
        WHERE category_type = 'Product Defect'
        GROUP BY COALESCE(test_name, '')
        HAVING COUNT(*) > 0
        ORDER BY defect_count DESC
    """
    with connection.cursor() as cursor:
        cursor.execute(sql)
        rows = cursor.fetchall()

    result = {r[0] or "": int(r[1]) for r in rows}

    # Cache the result
    safe_cache_set(cache_key, result, CACHE_TTL)

    return result


def fetch_qe_failed_build_totals() -> Mapping[str, int]:
    """Get count of distinct failed builds per QE."""
    cache_key = _generate_cache_key('fetch_qe_failed_build_totals')

    # Try to get from cache first
    cached_result = safe_cache_get(cache_key)
    if cached_result is not None:
        return cached_result

    # If not in cache, fetch from database
    sql = f"""
        SELECT COALESCE(fullname, '') AS fullname, COUNT(DISTINCT build_number) AS build_count
        FROM {ETL_TABLE}
        WHERE build_number IS NOT NULL
        GROUP BY COALESCE(fullname, '')
    """
    with connection.cursor() as cursor:
        cursor.execute(sql)
        rows = cursor.fetchall()

    result = {r[0] or "": int(r[1]) for r in rows}

    # Cache the result
    safe_cache_set(cache_key, result, CACHE_TTL)

    return result
