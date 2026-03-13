from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path, PureWindowsPath
from typing import Dict, List

import asyncio
import sys

sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))
from qm_app.services.test_result_service.test_result_service import TestResultService
from qm_app.services.test_result_service.models import SuiteResult
from qm_app.utils.logger import app_logger as LOGGER

with open(Path(__file__).parent / "suites.json", "r") as f:
    suites = json.load(f)


class IOSService(TestResultService):  # noqa: D401
    """iOS-specific service for gathering test results from iOS test suites on Windows host."""

    def __init__(
        self,
        host: str = "10.197.82.157",
        username: str = "administrator",
        password: str = "newman1#",
        *,
        suites_base_dir: str = "C:\\Automation\\TestSuites\\Library",
        branch: str = "m2021",
    ) -> None:
        super().__init__(
            host=host,
            username=username,
            password=password,
            suites_base_dir=suites_base_dir,
            platform="ios",
        )
        self._branch = branch

    # -----------------------------------------------------------------------------
    # Implementation of abstract methods for iOS platform
    # -----------------------------------------------------------------------------

    def _get_suite_names(self, json_key: str | None = None) -> List[str]:
        """Get iOS suite names from configuration."""
        if json_key is None:
            json_key = "snow_suites_ios"
        return suites.get(json_key, [])

    def _get_result_paths(self, suite: str) -> Dict[str, PureWindowsPath]:
        """Get iOS-specific paths for test results on Windows."""
        base_path = PureWindowsPath(self._suites_base_dir) / suite / f"Output[{self._branch}]" / "MacOS"
        xml_path = base_path
        result_path = xml_path / "junit.xml"
        image_path = base_path / f"{suite}_image"

        return {
            "base_path": base_path,
            "xml_path": xml_path,
            "result_path": result_path,
            "image_path": image_path,
        }

    def _get_remote_script(self, result_path: PureWindowsPath) -> str:
        """Legacy method - not used anymore as we download and parse files locally."""
        # This method is required by the abstract base class but not used in iOS service
        # since we override _fetch_suite_data_async to use local parsing approach
        return "echo 'iOS service uses local parsing approach, not remote script'"

    def _get_image_replace_paths(self, suite: str, device_name: str) -> Dict[str, PureWindowsPath]:
        """Get iOS-specific paths for image replacement on Windows."""
        base_path = PureWindowsPath(self._suites_base_dir) / suite / f"Output[{self._branch}]" / "MacOS"
        src_path = base_path / f"{suite}_image"

        # Determine baseline path based on branch
        if self._branch == "m2021":
            dest_path = PureWindowsPath(self._suites_base_dir) / suite / "Baselines"
        else:
            dest_path = PureWindowsPath(self._suites_base_dir) / suite / f"Baselines{self._branch}"

        return {
            "base_path": base_path,
            "src_path": src_path,
            "dest_path": dest_path,
        }

    def _get_image_replace_script(self, src_path: PureWindowsPath, dest_path: PureWindowsPath) -> str:
        """Get iOS-specific script for image replacement on Windows."""
        # Create a compact PowerShell script using semicolons to separate statements
        # This avoids issues with multi-line scripts in -Command parameter
        powershell_script = (
            f"$ErrorActionPreference = 'Stop'; "
            f"$SRC = '{src_path}'; "
            f"$DEST = '{dest_path}'; "
            f"if (-not (Test-Path $SRC)) {{ Write-Output 'source_missing'; exit 2 }}; "
            f"if (-not (Test-Path $DEST)) {{ New-Item -ItemType Directory -Path $DEST -Force | Out-Null }}; "
            f"try {{ "
            f"$imageFiles = Get-ChildItem -Path $SRC -File -Include *.png,*.jpg,*.jpeg,*.gif,*.bmp,*.tiff -Recurse; "
            f"foreach ($file in $imageFiles) {{ "
            f"$relativePath = $file.FullName.Substring($SRC.Length + 1); "
            f"$destFile = Join-Path $DEST $relativePath; "
            f"$destDir = Split-Path $destFile -Parent; "
            f"if (-not (Test-Path $destDir)) {{ New-Item -ItemType Directory -Path $destDir -Force | Out-Null }}; "
            f"Copy-Item -Path $file.FullName -Destination $destFile -Force }}; "
            f"Write-Output 'success'; "
            f"exit 0 "
            f"}} catch {{ Write-Error $_.Exception.Message; exit 1 }}"
        )

        # Wrap the PowerShell script in explicit PowerShell execution command
        return f"powershell.exe -ExecutionPolicy Bypass -Command \"{powershell_script}\""

    # -----------------------------------------------------------------------------
    # iOS-specific public API
    # -----------------------------------------------------------------------------

    async def get_ios_test_results_async(
        self, suite_names: List[str] | None = None
    ) -> List[SuiteResult]:  # noqa: D401
        """iOS-specific async method for getting test results."""
        return await self.get_test_results_async(suite_names, "snow_suites_ios")

    # Synchronous wrapper for legacy callers ------------------------------------
    def get_ios_test_results(self, suite_names: List[str] | None = None) -> List[SuiteResult]:  # noqa: D401
        """Sync wrapper that delegates to the async implementation using asgiref."""
        return self.get_test_results(suite_names, "snow_suites_ios")

    # -----------------------------------------------------------------------------
    # iOS-specific helper methods
    # -----------------------------------------------------------------------------

    async def _download_junit_xml(self, result_path: PureWindowsPath) -> str | None:
        """Download junit.xml file from remote host to local temporary file and return content."""
        await self._ensure_connection_async()
        assert self._conn is not None

        try:
            # Create PowerShell script to read junit.xml content
            powershell_script = (
                f"$ErrorActionPreference = 'Stop'; "
                f"$xmlFile = '{result_path}'; "
                f"if (Test-Path $xmlFile) {{ "
                f"Get-Content $xmlFile -Raw "
                f"}} else {{ "
                f"Write-Output 'FILE_NOT_FOUND' "
                f"}}"
            )

            # Execute script to get file content
            script_cmd = f"powershell.exe -ExecutionPolicy Bypass -Command \"{powershell_script}\""
            result = await self._conn.run(script_cmd, check=False)

            if result.exit_status != 0:
                return None

            content = result.stdout or ""
            if isinstance(content, bytes):
                content = content.decode("utf-8", errors="replace")

            if "FILE_NOT_FOUND" in content:
                return None

            return content.strip()
        except Exception as e:
            LOGGER.error("Failed to download junit.xml for path %s: %s", result_path, e)
            return None

    async def _download_xml_files_for_image_comparison(self, xml_path: PureWindowsPath) -> int:
        """Download and parse XML files for image comparison failures."""
        await self._ensure_connection_async()
        assert self._conn is not None

        try:
            # PowerShell script to get all XML files and parse them for image comparison failures
            powershell_script = (
                f"$ErrorActionPreference = 'Continue'; "
                f"$xmlPath = '{xml_path}'; "
                f"$imageFailures = 0; "
                f"if (Test-Path $xmlPath) {{ "
                f"$xmlFiles = Get-ChildItem -Path $xmlPath -Filter '*.xml' -Recurse; "
                f"foreach ($file in $xmlFiles) {{ "
                f"try {{ "
                f"[xml]$xmlContent = Get-Content $file.FullName; "
                f"$compareImageActions = $xmlContent.SelectNodes('//action[@name=\"CompareImage\"]'); "
                f"foreach ($action in $compareImageActions) {{ "
                f"$result = $action.SelectSingleNode('result'); "
                f"if ($result -and $result.GetAttribute('status') -eq 'Fail') {{ $imageFailures++ }} "
                f"}} "
                f"}} catch {{ }} "
                f"}} "
                f"}}; "
                f"Write-Output $imageFailures"
            )

            script_cmd = f"powershell.exe -ExecutionPolicy Bypass -Command \"{powershell_script}\""
            result = await self._conn.run(script_cmd, check=False)

            if result.exit_status == 0:
                output = result.stdout or "0"
                if isinstance(output, bytes):
                    output = output.decode("utf-8", errors="replace")
                try:
                    return int(output.strip())
                except ValueError:
                    return 0
            return 0

        except Exception as e:
            LOGGER.error("Failed to parse XML files for image comparison: %s", e)
            return 0

    def _parse_junit_xml(self, xml_content: str) -> Dict:
        """Parse junit.xml content to extract test results and failure details."""
        try:
            root = ET.fromstring(xml_content)

            total = 0
            crash = 0
            errors = []
            testcases = []

            # Find all testcase elements
            for testcase in root.findall(".//testcase"):
                total += 1

                testcase_info = {
                    'classname': testcase.get('classname', ''),
                    'name': testcase.get('name', ''),
                    'time': testcase.get('time', '0'),
                    'status': 'pass',
                    'failure_message': None
                }

                # Check for failures
                failure = testcase.find('failure')
                if failure is not None:
                    crash += 1
                    testcase_info['status'] = 'fail'
                    testcase_info['failure_message'] = failure.get('message', '')
                    if failure.get('message'):
                        errors.append(failure.get('message'))

                testcases.append(testcase_info)

            return {
                'total': total,
                'crash': crash,
                'errors': list(set(errors)),  # Remove duplicates
                'testcases': testcases
            }

        except ET.ParseError:
            return {
                'total': 0,
                'crash': 0,
                'errors': [],
                'testcases': []
            }

    def _parse_image_comparison_xml(self, xml_content: str) -> int:
        """Parse XML files to count image comparison failures."""
        try:
            root = ET.fromstring(xml_content)

            failures = 0
            # Find all CompareImage actions with Fail status
            for action in root.findall(".//action[@name='CompareImage']"):
                result = action.find('result')
                if result is not None and result.get('status') == 'Fail':
                    failures += 1

            return failures

        except ET.ParseError:
            return 0

    # -----------------------------------------------------------------------------
    # Override base class method to use local parsing approach
    # -----------------------------------------------------------------------------

    async def _fetch_suite_data_async(self, suite: str) -> SuiteResult:
        """Override to download junit.xml locally and use helper functions for parsing."""
        await self._ensure_connection_async()

        paths = self._get_result_paths(suite)
        result_path = paths["result_path"]
        xml_path = paths["xml_path"]

        # Get file modification timestamp first
        test_timestamp = None
        try:
            timestamp_script = (
                f"$ErrorActionPreference = 'Continue'; "
                f"$xmlFile = '{result_path}'; "
                f"if (Test-Path $xmlFile) {{ "
                f"$fileInfo = Get-Item $xmlFile; "
                f"$fileInfo.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss') "
                f"}} else {{ Write-Output 'null' }}"
            )
            script_cmd = f"powershell.exe -ExecutionPolicy Bypass -Command \"{timestamp_script}\""
            assert self._conn is not None  # for type checker
            result = await self._conn.run(script_cmd, check=False)

            if result.exit_status == 0:
                timestamp_str = result.stdout or "null"
                if isinstance(timestamp_str, bytes):
                    timestamp_str = timestamp_str.decode("utf-8", errors="replace")
                timestamp_str = timestamp_str.strip()

                if timestamp_str != "null":
                    try:
                        test_timestamp = datetime.strptime(timestamp_str, "%Y-%m-%d %H:%M:%S")
                    except ValueError:
                        test_timestamp = None
        except Exception:
            test_timestamp = None

        # Download and parse junit.xml content
        xml_content = await self._download_junit_xml(result_path)
        if xml_content is None:
            LOGGER.warning("Failed to download junit.xml for suite %s, returning empty result", suite)
            return SuiteResult(
                suite=suite,
                total_cnt=0,
                mismatch_cnt=0,
                crash_cnt=0,
                test_timestamp=test_timestamp,
                errors=[],
                platform=self._platform,
            )

        # Parse junit.xml using helper function
        junit_data = self._parse_junit_xml(xml_content)

        # Get image comparison failures (mismatch count)
        mismatch_cnt = await self._download_xml_files_for_image_comparison(xml_path)

        return SuiteResult(
            suite=suite,
            total_cnt=junit_data.get("total", 0),
            mismatch_cnt=mismatch_cnt,
            crash_cnt=junit_data.get("crash", 0),
            test_timestamp=test_timestamp,
            errors=junit_data.get("errors", []),
            platform=self._platform,
        )


async def _main() -> None:  # noqa: D401
    """CLI entrypoint for ad-hoc execution and debugging."""

    ios_service = IOSService(branch="iOS26")
    try:
        suites = ["T200_DossierNGM"]  # Example suite

        # Get test results example
        suite_results = await ios_service.get_ios_test_results_async(suites)
        print(f"Retrieved {len(suite_results)} suite results")
        for result in suite_results:
            print(f"Suite: {result.suite}, Platform: {result.platform}, Total: {result.total_cnt}")

        # Replace images example
        # replace_results = await ios_service.replace_images(suites)
        # print(replace_results)
    finally:
        ios_service.close()


if __name__ == "__main__":
    asyncio.run(_main())
