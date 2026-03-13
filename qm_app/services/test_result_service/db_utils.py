import sys
from pathlib import Path
from typing import List, Tuple
import os
import django
from datetime import datetime

# Django model & DB helpers ----------------------------------------------------
from django.utils import timezone
from asgiref.sync import sync_to_async, async_to_sync
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()
from qm_app.services.test_result_service.android_service import AndroidService
from qm_app.utils.logger import app_logger as LOGGER
from qm_app.services.test_result_service.models import SuiteResult
from qm_app.services.test_result_service.models import ReplaceImageResult
from qm_app.services.test_result_service.models import DefectUpdate

from qm_app.models.test_result_models import TestResult
from qm_app.services.db_service.db_operation import bulk_update_or_create


async def save_suite_results_async(suite_results: List[SuiteResult], platform: str = "android") -> Tuple[int, int]:  # noqa: D401
    """Persist *suite_results* to the TestResult table.
    TestResult table can be TestResult or iOSTestResult.

    Uses the generic ``bulk_update_or_create`` utility to minimise DB round-trips.

    Returns
    -------
    Tuple[int, int]
        (created_count, updated_count)
    """

    if not suite_results:
        return 0, 0

    objects_data = []

    for res in suite_results:
        # Skip entries without a timestamp – model field is non-nullable
        if res.test_timestamp is None:
            LOGGER.debug("Skipping suite %s - no timestamp", res.suite)
            continue
        if res.mismatch_cnt == 0 and res.crash_cnt == 0:
            LOGGER.debug("Skipping suite %s - no mismatch or crash", res.suite)
            continue

        key_dict = {
            "test_suite": res.suite,
            "test_timestamp": timezone.make_aware(res.test_timestamp) if timezone.is_naive(res.test_timestamp) else res.test_timestamp,
            "platform": platform,
        }

        update_dict = {
            "mismatch_cnt": res.mismatch_cnt,
            "crash_cnt": res.crash_cnt,
            "total_cnt": res.total_cnt,
            "errors": res.errors,
            "platform": platform,
        }

        objects_data.append((key_dict, update_dict))

    if not objects_data:
        return 0, 0

    created_cnt, updated_cnt = await sync_to_async(bulk_update_or_create)(
        TestResult,
        objects_data,
        id_field=["test_suite", "test_timestamp", "platform"],
        batch_size=1000,
    )
    LOGGER.info("%s TestResult bulk upsert: %s created, %s updated", platform, created_cnt, updated_cnt)
    return created_cnt, updated_cnt


def save_suite_results(suite_results: List[SuiteResult]) -> Tuple[int, int]:  # noqa: D401
    """Synchronous wrapper around *save_suite_results_async*."""
    return async_to_sync(save_suite_results_async)(suite_results)


# ---------------------------------------------------------------------------
# Baseline-update handling
# ---------------------------------------------------------------------------


async def update_baseline_status_async(results: List[ReplaceImageResult], platform: str = "android") -> Tuple[int, int]:  # noqa: D401
    """Set ``baseline_update``=True for the latest record of each suite.

    Parameters
    ----------
    results: List[ReplaceImageResult]
        Output from image replacement; only items with ``result == 1`` are considered.
    """

    # Filter successful results
    suites = [r.suite for r in results if r.result == 0]

    if not suites:
        return 0, 0

    objects_data = []

    for suite in suites:
        # Use sync_to_async for the ORM query
        latest = await sync_to_async(
            lambda: TestResult.objects.filter(test_suite=suite, platform=platform).order_by("-test_timestamp").first()  # type: ignore[attr-defined]
        )()
        if latest is None:
            LOGGER.warning("No TestResult found for suite %s when updating baseline flag", suite)
            continue

        key_dict = {"id": latest.id}
        update_dict = {"baseline_update": True}
        objects_data.append((key_dict, update_dict))

    if not objects_data:
        return 0, 0

    created, updated = await sync_to_async(bulk_update_or_create)(
        TestResult,
        objects_data,
        id_field="id",
    )

    # We expect only updates, not creations
    LOGGER.info("Baseline flag updated for %s records", updated)
    return created, updated


def update_baseline_status(results: List[ReplaceImageResult], platform: str = "android") -> tuple[int, int]:  # noqa: D401
    """Sync wrapper around *update_baseline_status_async*."""
    return async_to_sync(update_baseline_status_async)(results, platform)


# ---------------------------------------------------------------------------
# Baseline-update handling by ID
# ---------------------------------------------------------------------------


async def update_baseline_status_by_ids_async(test_ids: List[int], platform: str = "android") -> Tuple[int, int]:  # noqa: D401
    """Set ``baseline_update``=True for TestResult records by their IDs.

    Parameters
    ----------
    test_ids: List[int]
        List of TestResult.id values to update.
    """

    if not test_ids:
        return 0, 0

    objects_data = []

    for test_id in test_ids:
        # Verify record exists using sync_to_async
        exists = await sync_to_async(
            lambda id=test_id: TestResult.objects.filter(id=id, platform=platform).exists()  # type: ignore[attr-defined]
        )()
        if not exists:
            LOGGER.warning("TestResult with ID %s not found when updating baseline flag", test_id)
            continue

        key_dict = {"id": test_id}
        update_dict = {"baseline_update": True}
        objects_data.append((key_dict, update_dict))

    if not objects_data:
        return 0, 0

    created, updated = await sync_to_async(bulk_update_or_create)(
        TestResult,
        objects_data,
        id_field="id",
    )

    # We expect only updates, not creations
    LOGGER.info("Baseline flag updated for %s records by ID", updated)
    return created, updated


def update_baseline_status_by_ids(test_ids: List[int], platform: str = "android") -> Tuple[int, int]:  # noqa: D401
    """Sync wrapper around *update_baseline_status_by_ids_async*."""
    return async_to_sync(update_baseline_status_by_ids_async)(test_ids, platform)


@sync_to_async
def get_latest_results_async(platform: str = "android") -> List[TestResult]:
    """Return latest `TestResult` per suite sorted by id ascending."""
    from django.db.models import Max
    from django.db.models import Q

    # Get the latest timestamp for each test suite
    latest_timestamps = (
        TestResult.objects.filter(platform=platform)  # type: ignore[attr-defined]
        .values("test_suite")
        .annotate(max_timestamp=Max("test_timestamp"))
        .values("test_suite", "max_timestamp")
    )

    # Build a query to get the actual records with those timestamps
    query = Q()
    for entry in latest_timestamps:
        new_q = Q(
            test_suite=entry["test_suite"],
            test_timestamp=entry["max_timestamp"],
            platform=platform
        )
        query = query | new_q  # type: ignore[operator]

    if not query:
        return []

    # First get distinct records (ordered by test_suite for PostgreSQL DISTINCT ON requirement)
    distinct_results = list(
        TestResult.objects.filter(query)  # type: ignore[attr-defined]
        .order_by("test_suite", "-test_timestamp")
        .distinct("test_suite")
    )

    # Then sort the final results by test_timestamp descending (handle None values)
    return sorted(distinct_results, key=lambda x: x.test_timestamp or datetime.min, reverse=True)


# ---------------------------------------------------------------------------
# Defect counts update
# ---------------------------------------------------------------------------


async def update_defects_async(updates: List[DefectUpdate], platform: str = "android") -> Tuple[int, int]:  # noqa: D401
    """Update *defects* JSON field for the latest test result of each suite."""

    if not updates:
        return 0, 0

    objects_data = []

    for upd in updates:
        # Use sync_to_async for the ORM query
        latest = await sync_to_async(
            lambda suite=upd.suite: TestResult.objects.filter(test_suite=suite, platform=platform).order_by("-test_timestamp").first()  # type: ignore[attr-defined]
        )()
        if latest is None:
            LOGGER.warning("No TestResult found for suite %s when updating defects", upd.suite)
            continue

        key_dict = {"id": latest.id}
        update_dict = {"defects": upd.defects}
        objects_data.append((key_dict, update_dict))

    if not objects_data:
        return 0, 0

    created, updated = await sync_to_async(bulk_update_or_create)(
        TestResult,
        objects_data,
        id_field="id",
    )

    LOGGER.info("Defects JSON updated for %s records", updated)
    return created, updated


def update_defects(updates: List[DefectUpdate], platform: str = "android") -> Tuple[int, int]:  # noqa: D401
    """Sync wrapper around *update_defects_async*."""
    return async_to_sync(update_defects_async)(updates, platform)


# ---------------------------------------------------------------------------
# Defect counts update by ID
# ---------------------------------------------------------------------------


async def update_defects_by_ids_async(test_ids: List[int], defects: List[str], platform: str = "android") -> Tuple[int, int]:  # noqa: D401
    """Update *defects* JSON field for TestResult records by their IDs.

    Parameters
    ----------
    test_ids: List[int]
        List of TestResult.id values to update.
    defects: List[str]
        List of defect strings to set for all specified records.
    """

    if not test_ids:
        return 0, 0

    objects_data = []

    for test_id in test_ids:
        # Verify record exists using sync_to_async
        exists = await sync_to_async(
            lambda id=test_id: TestResult.objects.filter(id=id, platform=platform).exists()  # type: ignore[attr-defined]
        )()
        if not exists:
            LOGGER.warning("TestResult with ID %s not found when updating defects", test_id)
            continue

        key_dict = {"id": test_id}
        update_dict = {"defects": defects}
        objects_data.append((key_dict, update_dict))

    if not objects_data:
        return 0, 0

    created, updated = await sync_to_async(bulk_update_or_create)(
        TestResult,
        objects_data,
        id_field="id",
    )

    LOGGER.info("Defects JSON updated for %s records by ID", updated)
    return created, updated


def update_defects_by_ids(test_ids: List[int], defects: List[str], platform: str = "android") -> Tuple[int, int]:  # noqa: D401
    """Sync wrapper around *update_defects_by_ids_async*."""
    return async_to_sync(update_defects_by_ids_async)(test_ids, defects, platform)


if __name__ == "__main__":
    android_service = AndroidService()
    suites = ["Library_Dossier_MicroChart"]
    results = android_service.get_android_test_results(suites)
    result = save_suite_results(results)
    print(result)
