from __future__ import annotations

import asyncio
import json
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Dict, List

import sys
import asyncssh

from asgiref.sync import async_to_sync


sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))
from qm_app.utils.logger import app_logger as LOGGER
from qm_app.services.test_result_service.models import SuiteResult
from qm_app.services.test_result_service.models import ReplaceImageResult
from qm_app.utils.retry import api_retry, async_circuit_breaker, external_api_breaker


class TestResultService(ABC):  # noqa: D401
    """Base service class for connecting to remote hosts and gathering test results."""

    _SSH_CONNECT_TIMEOUT = 30  # seconds

    def __init__(
        self,
        host: str,
        username: str,
        password: str,
        *,
        suites_base_dir: str | PurePosixPath,
        platform: str = "generic",
    ) -> None:
        self._host = host
        self._username = username
        self._password = password
        self._suites_base_dir = PurePosixPath(str(suites_base_dir))
        self._platform = platform
        self._conn: asyncssh.SSHClientConnection | None = None
        # Connection will be created lazily in the first async call to avoid
        # cross-event-loop issues when this class is constructed in synchronous
        # code but used inside an asynchronous context later.

        LOGGER.debug("%s initialised for %s@%s (lazy SSH connect)", self.__class__.__name__, username, host)

    # -----------------------------------------------------------------------------
    # Abstract methods - must be implemented by subclasses
    # -----------------------------------------------------------------------------

    @abstractmethod
    def _get_suite_names(self, json_key: str | None = None) -> List[str]:
        """Get list of suite names for the platform."""
        pass

    @abstractmethod
    def _get_result_paths(self, suite: str) -> Dict[str, PurePosixPath]:
        """Get platform-specific paths for test results."""
        pass

    @abstractmethod
    def _get_remote_script(self, result_path: PurePosixPath) -> str:
        """Get platform-specific remote script for collecting test data."""
        pass

    @abstractmethod
    def _get_image_replace_paths(self, suite: str, device_name: str) -> Dict[str, PurePosixPath]:
        """Get platform-specific paths for image replacement."""
        pass

    @abstractmethod
    def _get_image_replace_script(self, src_path: PurePosixPath, dest_path: PurePosixPath) -> str:
        """Get platform-specific script for image replacement."""
        pass

    # -----------------------------------------------------------------------------
    # Public API
    # -----------------------------------------------------------------------------

    async def _ensure_connection_async(self) -> None:  # noqa: D401
        """Establish the SSH connection if it hasn't been created yet."""
        if self._conn is not None:
            return

        LOGGER.info("Connecting to SSH host %s@%s…", self._username, self._host)
        try:
            self._conn = await asyncssh.connect(
                self._host,
                username=self._username,
                password=self._password,
                known_hosts=None,  # Disable host key checking for internal network
                login_timeout=self._SSH_CONNECT_TIMEOUT,
            )
            LOGGER.info("SSH connection established to %s", self._host)
        except (OSError, asyncssh.Error) as exc:  # pragma: no cover
            LOGGER.error("SSH connection failed: %s", exc)
            raise

    async def get_test_results_async(
        self, suite_names: List[str] | None = None, json_key: str | None = None
    ) -> List[SuiteResult]:  # noqa: D401
        """Async variant returning aggregated results for the provided *suite_names*."""
        await self._ensure_connection_async()

        if not suite_names:
            suite_names = self._get_suite_names(json_key)
        if not suite_names:
            return []

        results = []
        for suite in suite_names:
            results.append(await self._fetch_suite_data_async(suite))
        return results

        # async with semaphore:
        #     tasks = [self._fetch_suite_data_async(suite) for suite in suite_names]
        #     results: List[SuiteResult] = await asyncio.gather(*tasks, return_exceptions=True)
        #     results = [result for result in results if not isinstance(result, Exception)]
        #     return results

    # Synchronous wrapper for legacy callers ------------------------------------
    def get_test_results(self, suite_names: List[str] | None = None, json_key: str | None = None) -> List[SuiteResult]:  # noqa: D401
        """Sync wrapper that delegates to the async implementation using asgiref."""
        return async_to_sync(self.get_test_results_async)(suite_names, json_key)

    # ----------------------------------------------------------------------
    # Remote baseline replacement helpers
    # ----------------------------------------------------------------------

    @async_circuit_breaker(external_api_breaker)
    @api_retry
    async def _replace_images_async(
        self,
        suite: str,
        device_name: str = "TabS8",
    ) -> ReplaceImageResult:  # noqa: D401
        """Copy output images of *suite* to the corresponding baseline folder.

        Parameters
        ----------
        suite: str
            Suite folder name under ``self._suites_base_dir``.
        device_name: str, default ``TabS8``
            Baseline device folder name.
        """

        await self._ensure_connection_async()

        paths = self._get_image_replace_paths(suite, device_name)
        src_path = paths["src_path"]
        dest_path = paths["dest_path"]

        remote_script = self._get_image_replace_script(src_path, dest_path)

        assert self._conn is not None  # for type checkers
        try:
            result = await self._conn.run(remote_script, check=False)
        except Exception as e:
            LOGGER.error("Failed to replace images for suite %s: %s", suite, e)
            raise e

        if result.exit_status == 0:
            LOGGER.info("Replaced baseline images for suite %s → %s", suite, device_name)
            return ReplaceImageResult(suite=suite, result=0, error_message=None)

        # Error handling
        stdout_str = result.stdout or ""
        if isinstance(stdout_str, bytes):
            stdout_str = stdout_str.decode("utf-8", errors="replace")

        if result.exit_status == 2 and "source_missing" in stdout_str:
            err_msg = "Source output directory not found"
        else:
            stderr_str = result.stderr or ""
            if isinstance(stderr_str, bytes):
                stderr_str = stderr_str.decode("utf-8", errors="replace")
            err_msg = stderr_str.strip() or "Unknown error during copy"

        LOGGER.error("Failed to replace images for suite %s: %s", suite, err_msg)
        return ReplaceImageResult(suite=suite, result=1, error_message=err_msg)

    async def replace_images(
        self,
        suites: List[str],
        device_name: str = "TabS8",
    ) -> List[ReplaceImageResult]:  # noqa: D401
        """Replace baseline images for *suites* concurrently.

        Parameters
        ----------
        service: AndroidService
            An instance of ``AndroidService`` already initialised.
        suites: List[str]
            List of suite folder names.
        device_name: str, default "TabS8"
            Baseline device folder.

        Returns
        -------
        List[ReplaceImageResult]
            Outcome for each suite in the same order as input list.
        """

        # async with semaphore:
        #     tasks = [self._replace_images_async(suite, device_name) for suite in suites]
        #     results = await asyncio.gather(*tasks, return_exceptions=True)
        #     results = [result for result in results if not isinstance(result, Exception)]
        #     return results
        results = []
        for suite in suites:
            results.append(await self._replace_images_async(suite, device_name))
        return results

    # -------------------------------------------------------------------------
    # Internal helpers
    # -------------------------------------------------------------------------
    @async_circuit_breaker(external_api_breaker)
    @api_retry
    async def _fetch_suite_data_async(self, suite: str) -> SuiteResult:  # noqa: D401
        await self._ensure_connection_async()

        paths = self._get_result_paths(suite)
        result_path = paths["result_path"]

        # Get platform-specific remote script
        remote_script = self._get_remote_script(result_path)
        # Execute script
        assert self._conn is not None  # Safeguard for static analyzers
        try:
            result = await self._conn.run(remote_script, check=False)
        except Exception as e:
            LOGGER.error("Failed to fetch suite data for suite %s: %s", suite, e)
            raise e

        if result.exit_status != 0:
            LOGGER.error("Failed to fetch suite data for suite %s: %s", suite, result.stderr)
            return SuiteResult(
                suite=suite,
                total_cnt=0,
                mismatch_cnt=0,
                crash_cnt=0,
                test_timestamp=None,
                errors=[],
                platform=self._platform,
            )

        try:
            stdout = result.stdout or ""
            data = json.loads(stdout.strip())
        except json.JSONDecodeError:  # pragma: no cover
            LOGGER.error("Failed to parse SSH output for suite %s: %s", suite, stdout)
            data = {"total": 0, "mismatch": 0, "crash": 0, "ts": None}

        ts_val = data.get("ts")

        def _parse_ts(value: str | int | None) -> datetime | None:  # noqa: D401
            """Parse *value* into ``datetime`` handling different formats.

            Supported formats
            1. Epoch seconds (e.g. ``1722215937``)
            2. ISO-like string with fractional nanoseconds & timezone
               ``YYYY-MM-DD HH:MM:SS.fffffffff +0800``
            """

            if value in (None, "null", "None", ""):
                return None

            str_val = str(value).strip()

            # Epoch seconds
            if str_val.isdigit():
                try:
                    return datetime.fromtimestamp(int(str_val))
                except (OSError, ValueError):
                    pass

            # Try fromisoformat directly (handles up to microseconds, with optional offset)
            try:
                return datetime.fromisoformat(str_val)
            except ValueError:
                pass

            # Handle nanoseconds + timezone ("2025-07-29 03:06:17.903975922 +0800")
            try:
                date_part, tz_part = str_val.rsplit(" ", 1)
                if "." in date_part:
                    base, frac = date_part.split(".", 1)
                    micro = frac[:6]  # take first 6 digits
                    date_part_clean = f"{base}.{micro}"
                    fmt = "%Y-%m-%d %H:%M:%S.%f %z"
                else:
                    date_part_clean = date_part
                    fmt = "%Y-%m-%d %H:%M:%S %z"

                return datetime.strptime(f"{date_part_clean} {tz_part}", fmt)
            except Exception:  # pragma: no cover
                return None

        ts_dt: datetime | None = _parse_ts(ts_val)

        # Parse and sanitize error list (delimited by '|')
        raw_errors: str = data.get("errors", "") or ""
        error_list = [err for err in raw_errors.split("|") if err]

        return SuiteResult(
            suite=suite,
            total_cnt=int(data.get("total", 0)),
            mismatch_cnt=int(data.get("mismatch", 0)),
            crash_cnt=int(data.get("crash", 0)),
            test_timestamp=ts_dt,
            errors=error_list,
            platform=self._platform,
        )

    # -------------------------------------------------------------------------
    # Cleanup helpers
    # -------------------------------------------------------------------------
    def close(self) -> None:  # noqa: D401
        """Close SSH connection."""
        if self._conn is not None:
            loop = getattr(self._conn, "_loop", None)
            if loop is not None and loop.is_closed():
                # Cannot call any coroutine scheduling on a closed loop.
                LOGGER.debug("Event loop already closed – skipping graceful SSH shutdown.")
            else:
                try:
                    self._conn.close()
                    async_to_sync(self._conn.wait_closed)()
                except RuntimeError as exc:  # pragma: no cover
                    LOGGER.debug("SSH connection close skipped due to loop error: %s", exc)

    def __del__(self):  # noqa: D401
        self.close()


async def _main() -> None:  # noqa: D401
    """CLI entrypoint for ad-hoc execution and debugging."""
    # TestResultService is now abstract and cannot be instantiated directly
    # Use AndroidService or other concrete implementations
    print("TestResultService is an abstract base class. Use concrete implementations like AndroidService.")


if __name__ == "__main__":
    asyncio.run(_main())
