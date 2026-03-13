import json
from pathlib import Path
from typing import List

from asgiref.sync import sync_to_async
from django.contrib.auth.decorators import login_required, user_passes_test
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse


from qm_app.services.test_result_service.android_service import AndroidService
from qm_app.services.test_result_service.db_utils import (
    save_suite_results_async,
    update_baseline_status_async,
    update_defects_by_ids_async,
)
from qm_app.services.test_result_service.db_utils import get_latest_results_async

# ---------------------------------------------------------------------------
# Async view ----------------------------------------------------------------
# ---------------------------------------------------------------------------


async def _load_suites_from_json(suite_type: str = "snow") -> List[str]:  # noqa: D401
    """Load suites from suites.json file based on type (snow or emma)."""
    def _load_json():
        json_path = Path(__file__).parent.parent / "services" / "test_result_service" / "suites.json"
        try:
            with open(json_path, 'r') as f:
                data = json.load(f)
                key = f"{suite_type}_suites_android"
                return data.get(key, [])
        except (FileNotFoundError, json.JSONDecodeError, KeyError):
            return []

    return await sync_to_async(_load_json)()


async def _get_latest_results(suite_type: str = None):
    """Get latest AndroidTestResult for each suite, optionally filtered by suite type."""
    all_results = await get_latest_results_async()

    if suite_type:
        # Filter results based on suite type
        suites = await _load_suites_from_json(suite_type)
        suite_set = set(suites)
        return [result for result in all_results if result.test_suite in suite_set]

    return all_results


@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
async def android_main(request: HttpRequest) -> HttpResponse:  # noqa: D401
    """Main Android page showing KPIs and action buttons."""

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "sync":
            # Sync results from remote host for both snow and emma
            snow_suites = await _load_suites_from_json("snow")
            emma_suites = await _load_suites_from_json("emma")
            all_suites = snow_suites + emma_suites

            service = AndroidService()
            try:
                suite_results = await service.get_android_test_results_async(all_suites)
            finally:
                service.close()

            await save_suite_results_async(suite_results)
            return await sync_to_async(redirect)(reverse("android:android_main"))

    # GET request – render main page with KPIs
    latest_results = await _get_latest_results()

    # Calculate summary counts
    total_suites = len(latest_results)
    total_mismatch_count = sum(int(result.mismatch_cnt) for result in latest_results)
    total_crash_count = sum(int(result.crash_cnt) for result in latest_results)

    context = {
        "total_suites": total_suites,
        "total_mismatch_count": total_mismatch_count,
        "total_crash_count": total_crash_count,
    }
    return await sync_to_async(render)(request, "android_result/android_main.html", context)


@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
async def android_details(request: HttpRequest) -> HttpResponse:  # noqa: D401
    """Android details page with Snow/Emma tabs."""

    # Get the active tab from query parameters
    active_tab = request.GET.get("tab", "snow")
    if active_tab not in ["snow", "emma"]:
        active_tab = "snow"

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "sync":
            # Sync results from remote host for the active tab
            suites = await _load_suites_from_json(active_tab)
            service = AndroidService()
            try:
                suite_results = await service.get_android_test_results_async(suites)
            finally:
                service.close()

            await save_suite_results_async(suite_results)
            return await sync_to_async(redirect)(f"{reverse('android:android_details')}?tab={active_tab}")

        if action == "update_baseline":
            suites = request.POST.getlist("suites")
            service = AndroidService()
            try:
                replace_results = await service.replace_images(suites)  # type: ignore[arg-type]
            finally:
                service.close()
            await update_baseline_status_async(replace_results)  # type: ignore[arg-type]
            return await sync_to_async(redirect)(f"{reverse('android:android_details')}?tab={active_tab}")

        if action == "update_defects":
            test_ids_str = request.POST.getlist("test_ids") or []
            test_ids = [int(tid) for tid in test_ids_str if tid.isdigit()]
            defects_json = request.POST.get("defects") or "[]"
            try:
                defects_list: List[str] = json.loads(str(defects_json))
            except json.JSONDecodeError:
                defects_list = []
            if test_ids:
                await update_defects_by_ids_async(test_ids, defects_list)
            return await sync_to_async(redirect)(f"{reverse('android:android_details')}?tab={active_tab}")

    # GET request – render details table
    latest_results = await _get_latest_results(active_tab)

    # Calculate summary counts for the active tab
    total_suites = len(latest_results)
    total_mismatch_count = sum(int(result.mismatch_cnt) for result in latest_results)
    total_crash_count = sum(int(result.crash_cnt) for result in latest_results)

    context = {
        "results": latest_results,
        "total_suites": total_suites,
        "total_mismatch_count": total_mismatch_count,
        "total_crash_count": total_crash_count,
        "active_tab": active_tab,
    }
    return await sync_to_async(render)(request, "android_result/android_details.html", context)
