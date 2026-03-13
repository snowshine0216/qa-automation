from __future__ import annotations

import json
from pathlib import Path, PurePosixPath
from typing import Dict, List

import asyncio
import sys

sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))
from qm_app.services.test_result_service.test_result_service import TestResultService
from qm_app.services.test_result_service.models import SuiteResult

with open(Path(__file__).parent / "suites.json", "r") as f:
    suites = json.load(f)


class AndroidService(TestResultService):  # noqa: D401
    """Android-specific service for gathering test results from Android test suites."""

    def __init__(
        self,
        host: str = "10.197.34.228",
        username: str = "func",
        password: str = "1qaz",
        *,
        suites_base_dir: str | PurePosixPath = "/home/func/hub/auto/library/suites",
    ) -> None:
        super().__init__(
            host=host,
            username=username,
            password=password,
            suites_base_dir=suites_base_dir,
            platform="android",
        )

    # -----------------------------------------------------------------------------
    # Implementation of abstract methods for Android platform
    # -----------------------------------------------------------------------------

    def _get_suite_names(self, json_key: str | None = None) -> List[str]:
        """Get Android suite names from configuration."""
        if json_key is None:
            json_key = "snow_suites_android"
        return suites.get(json_key, [])

    def _get_result_paths(self, suite: str) -> Dict[str, PurePosixPath]:
        """Get Android-specific paths for test results."""
        base_path = self._suites_base_dir / suite / "outputs" / "NewOutput"
        xml_path = base_path / "xml"
        result_path = xml_path / "result.xml"

        return {
            "base_path": base_path,
            "xml_path": xml_path,
            "result_path": result_path,
        }

    def _get_remote_script(self, result_path: PurePosixPath) -> str:
        """Get Android-specific remote script for collecting test data."""
        return f"""
            set -eo pipefail

            xml_file='{result_path}'

            # Fallback defaults when result.xml is missing
            if [ ! -f "$xml_file" ]; then
              total=0
              mismatch=0
              crash=0
              ts="null"
              errors=""
            else
              total=$(grep -o '<testcase ' "$xml_file" 2>/dev/null | wc -l || echo 0)
              mismatch=$(grep -o 'Image Comparison Failed\\|BaselineNotFound' "$xml_file" 2>/dev/null | wc -l || echo 0)
              crash=$(grep -o '<error>' "$xml_file" 2>/dev/null | wc -l || echo 0)
              ts=$(stat -c %w "$xml_file" 2>/dev/null || echo "null")
              # Collect unique error messages, separated by '|'
              errors=$(grep -i '<error>' "$xml_file" 2>/dev/null | awk -F'<error>|</error>' '{{print $2}}' | sort -u | tr '\\n' '|' | sed 's/|$//' || echo "")
            fi

            export total mismatch crash ts errors

            python3 - <<'PY'
import json, os

def safe_int(value, default=0):
    try:
        return int(str(value).strip())
    except (ValueError, TypeError):
        return default

print(json.dumps({{
    'total': safe_int(os.environ.get('total', 0)),
    'mismatch': safe_int(os.environ.get('mismatch', 0)),
    'crash': safe_int(os.environ.get('crash', 0)),
    'ts': os.environ.get('ts'),
    'errors': os.environ.get('errors', '')
}}))
PY
        """

    def _get_image_replace_paths(self, suite: str, device_name: str) -> Dict[str, PurePosixPath]:
        """Get Android-specific paths for image replacement."""
        base_path = self._suites_base_dir / suite / "outputs" / "NewOutput"
        src_path = base_path / "output"
        dest_path = self._suites_base_dir / suite / "baselines" / device_name

        return {
            "base_path": base_path,
            "src_path": src_path,
            "dest_path": dest_path,
        }

    def _get_image_replace_script(self, src_path: PurePosixPath, dest_path: PurePosixPath) -> str:
        """Get Android-specific script for image replacement."""
        return f"""
            set -eo pipefail

            SRC='{src_path}'
            DEST='{dest_path}'

            if [ ! -d "$SRC" ]; then
              echo "source_missing"
              exit 2
            fi

            mkdir -p "$DEST"
            cp -rf "$SRC"/. "$DEST"/
            exit $?
        """

    # -----------------------------------------------------------------------------
    # Android-specific public API
    # -----------------------------------------------------------------------------

    async def get_android_test_results_async(
        self, suite_names: List[str] | None = None
    ) -> List[SuiteResult]:  # noqa: D401
        """Android-specific async method for getting test results."""
        return await self.get_test_results_async(suite_names, "snow_suites_android")

    # Synchronous wrapper for legacy callers ------------------------------------
    def get_android_test_results(self, suite_names: List[str] | None = None) -> List[SuiteResult]:  # noqa: D401
        """Sync wrapper that delegates to the async implementation using asgiref."""
        return self.get_test_results(suite_names, "snow_suites_android")


async def _main() -> None:  # noqa: D401
    """CLI entrypoint for ad-hoc execution and debugging."""

    android_service = AndroidService()
    try:
        suites = ["Library_Dossier_Transaction"]

        # Get test results example
        suite_results = await android_service.get_android_test_results_async(suites)
        print(f"Retrieved {len(suite_results)} suite results")
        for result in suite_results:
            print(f"Suite: {result.suite}, Platform: {result.platform}, Total: {result.total_cnt}")

        # Replace images example
        # replace_results = await android_service.replace_images(suites)
        # print(replace_results)
    finally:
        android_service.close()


if __name__ == "__main__":
    asyncio.run(_main())
