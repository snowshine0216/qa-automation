"""
Utilities for cached lookups of ABA note analysis data.

This module provides safe, cached accessors for analysis metadata keyed
by note_id, plus a bulk helper that minimizes database roundtrips.
"""

from typing import Dict, Iterable, Optional, Tuple, List
from django.db import connection

from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set
from qm_app.utils.logger import app_logger as logger


def _fetch_note_analysis_from_db(note_ids: List[str]) -> Dict[str, Tuple[Optional[str], Optional[int], Optional[str]]]:
    """
    Fetch analysis tuples for a list of note_ids using a single SQL query.

    Returns mapping: note_id -> (note_title, category_id, category_type).
    """
    if not note_ids:
        logger.debug("_fetch_note_analysis_from_db called with empty note_ids list; returning empty result")
        return {}

    # Build parameter placeholders dynamically for IN clause
    placeholders = ",".join(["%s"] * len(note_ids))
    query = f"""
        SELECT
            b.note_id,
            b.note_title,
            b.category_id,
            c.category_type
        FROM
            qm_app_aba_lu_analysis AS b
        LEFT JOIN
            qm_app_lu_result_category AS c
            ON b.category_id = c.category_id
        WHERE b.note_id IN ({placeholders})
    """

    results: Dict[str, Tuple[Optional[str], Optional[int], Optional[str]]] = {}
    try:
        with connection.cursor() as cursor:
            logger.debug(
                "Executing bulk note analysis fetch for %d note_ids", len(note_ids)
            )
            cursor.execute(query, note_ids)
            for row in cursor.fetchall():
                note_id, note_title, category_id, category_type = row
                results[str(note_id).strip()] = (note_title, category_id, category_type)
        logger.debug(
            "Fetched %d analysis records from DB (requested %d)",
            len(results),
            len(note_ids),
        )
    except Exception as exc:
        logger.error(f"Bulk fetch of note analysis failed: {str(exc)}")
    return results


def get_note_analysis_data_cached(
    note_id: str, ttl_seconds: Optional[int] = 60 * 60
) -> Optional[Tuple[Optional[str], Optional[int], Optional[str]]]:
    """
    Get analysis metadata for a single note_id with cache protection.
    """
    if not note_id:
        logger.debug("get_note_analysis_data_cached called with empty note_id")
        return None

    cache_key = f"aba_note_analysis:{note_id.strip()}"
    cached = safe_cache_get(cache_key)
    if cached is not None:
        logger.debug("Cache hit for key %s", cache_key)
        return cached

    db_map = _fetch_note_analysis_from_db([note_id.strip()])
    value = db_map.get(note_id.strip())
    # Cache even None to avoid stampede on missing ids (short TTL)
    safe_cache_set(cache_key, value, timeout=ttl_seconds if value is not None else 5 * 60)
    if value is None:
        logger.debug("Cached negative lookup for %s with short TTL", cache_key)
    else:
        logger.debug("Cached analysis tuple for %s with TTL=%s", cache_key, ttl_seconds)
    return value


def get_note_analysis_bulk_cached(
    note_ids: Iterable[str], ttl_seconds: Optional[int] = 60 * 60
) -> Dict[str, Optional[Tuple[Optional[str], Optional[int], Optional[str]]]]:
    """
    Bulk variant that first checks cache, then queries DB for misses in chunks.
    """
    ids: List[str] = [note.strip() for note in note_ids if note and note.strip()]
    if not ids:
        logger.debug("get_note_analysis_bulk_cached called with no valid note_ids")
        return {}

    result: Dict[str, Optional[Tuple[Optional[str], Optional[int], Optional[str]]]] = {}
    misses: List[str] = []

    for note_id in ids:
        cache_key = f"aba_note_analysis:{note_id}"
        cached = safe_cache_get(cache_key)
        if cached is not None:
            result[note_id] = cached
            logger.debug("Bulk cache hit for key %s", cache_key)
        else:
            misses.append(note_id)

    if misses:
        logger.debug(
            "Bulk cache misses for %d/%d ids; proceeding to DB fetch",
            len(misses),
            len(ids),
        )
    else:
        logger.debug("All %d note_ids resolved from cache; no DB fetch needed", len(ids))

    # Query DB for misses in reasonable chunks to avoid giant IN clauses
    CHUNK = 500
    for i in range(0, len(misses), CHUNK):
        chunk = misses[i:i + CHUNK]
        logger.debug("Processing chunk %d-%d (size %d) for DB fetch", i, i + len(chunk) - 1, len(chunk))
        db_map = _fetch_note_analysis_from_db(chunk)
        for note_id in chunk:
            value = db_map.get(note_id)
            # Cache even None briefly to prevent repeated DB hits for missing ids
            safe_cache_set(
                f"aba_note_analysis:{note_id}",
                value,
                timeout=ttl_seconds if value is not None else 5 * 60,
            )
            if value is None:
                logger.debug(
                    "Cached negative lookup for aba_note_analysis:%s with short TTL",
                    note_id,
                )
            else:
                logger.debug(
                    "Cached analysis tuple for aba_note_analysis:%s with TTL=%s",
                    note_id,
                    ttl_seconds,
                )
            result[note_id] = value
    return result
