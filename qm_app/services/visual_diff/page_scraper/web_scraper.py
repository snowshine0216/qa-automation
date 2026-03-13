"""
Visual Diff Analyzer - Web Scraper Service
Intelligent web scraping for Jenkins test reports with multiple report formats support

Uses:
- BeautifulSoup4 for HTML parsing (fast, efficient, no browser overhead)
- httpx for async HTTP requests (inherited from base WebScraper)
- Jenkins authentication support
"""


import asyncio
import base64
from collections import defaultdict
from pathlib import Path
import sys
from typing import List, Dict, Optional, Tuple
from urllib.parse import urljoin

import os
import django


sys.path.append(
    str(Path(__file__).resolve().parent.parent.parent.parent.parent))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()
from qm_app.services.visual_diff.page_scraper.page_analyzer import PageAnalyzer
from qm_app.services.visual_diff.data_model import ReportType, JobInfo, TestCase, TestGroup, JenkinsCredentials, ImageModel
from qm_app.services.scraping.web_scraper import WebScraper
from qm_app.services.visual_diff.report_generator.report_generator import ReportGeneratorService
from qm_app.utils.logger import app_logger as logger
from qm_app.services.visual_diff.image_analyzer.image_url_converter import ImageURLConverter
from qm_app.services.visual_diff.image_analyzer.image_processor import ImageProcessor


class VisualDiffWebScraper(WebScraper):
    """
    Enhanced web scraping service for Jenkins test reports with Visual Diff analysis
    Supports multiple report formats: ExtentReport, HTML Report, Allure

    Features:
    - Jenkins authentication (Basic Auth via httpx)
    - BeautifulSoup4 for HTML parsing (static content)
    - Multiple report format support
    - Async HTTP requests for efficiency
    """

    def __init__(
        self,
        base_url: str,
        credentials: Optional[JenkinsCredentials] = None,
        # use_llm_fallback: bool = True
    ):
        """
        Initialize Visual Diff Web Scraper

        Args:
            base_url: Jenkins base URL
            credentials: Jenkins authentication credentials (username + API token)
            use_llm_fallback: Enable LLM-based page analysis fallback
        """
        super().__init__(concurrency_limit=10)
        self.base_url = base_url
        self.credentials = credentials
        self.failed_jobs: List[JobInfo] = []
        self.failed_tests: List[TestCase] = []
        self.page_analyzer = PageAnalyzer()
        self._auth_headers = self._build_auth_headers()

    def _build_auth_headers(self) -> Dict[str, str]:
        """
        Build HTTP authentication headers for Jenkins

        Returns:
            Dictionary with Authorization header if credentials provided
        """
        if self.credentials:
            auth_string = f"{self.credentials.username}:{self.credentials.password}"
            auth_bytes = auth_string.encode('ascii')
            auth_b64 = base64.b64encode(auth_bytes).decode('ascii')
            logger.info(
                f"Built authentication headers for user: {self.credentials.username}")
            return {'Authorization': f'Basic {auth_b64}'}
        return {}

    def _extract_screenshot_name(self, url: str) -> str:
        """
        Extract screenshot name from image URL

        Args:
            url: Image URL (e.g., "http://example.com/path/to/image.png")

        Returns:
            Screenshot filename (e.g., "image.png")
        """
        if not url:
            return "unknown.png"

        # Extract filename from URL path
        from urllib.parse import urlparse
        parsed = urlparse(url)
        path = parsed.path
        filename = path.split('/')[-1] if '/' in path else path

        # If no extension or empty, return default
        if not filename or '.' not in filename:
            return "screenshot.png"

        return filename

    async def _fetch_and_parse(self, url: str):
        """
        Fetch URL and parse HTML with BeautifulSoup

        Args:
            url: URL to fetch

        Returns:
            BeautifulSoup object or None if failed
        """
        html = await self.fetch_page(url)
        if html and html != 404:
            return await self.parse_html(html)
        return None

    async def scrape_jenkins_view(self, view_url: str, username: Optional[str] = None,
                                  password: Optional[str] = None, timeout: int = 10) -> List[JobInfo]:
        """
        Scrape Jenkins view page to extract all child jobs using BeautifulSoup

        Args:
            view_url: Jenkins view URL (e.g., http://ci-master.labs.microstrategy.com:8011/view/SNOW_JOBS/)

        Returns:
            List of job information
        """
        logger.info(f"Scraping Jenkins view: {view_url}")

        # # Fetch and parse the view page
        # soup = await self._fetch_and_parse(view_url)
        # if not soup:
        #     return []

        # Use PageAnalyzer to find child jobs
        job_links = PageAnalyzer.find_child_jobs_from_api(view_url, username, password, timeout)

        jobs = []
        for job_url in job_links:
            job_name = job_url.rstrip('/').split('/')[-1]
            job_info = JobInfo(
                job_name=job_name,
                job_url=job_url,
                status='FAILURE'  # Currently only scrape failed jobs
            )
            jobs.append(job_info)
            logger.info(f"Found job: {job_name}")

        logger.info(f"Total jobs found: {len(jobs)}")
        return jobs

    async def get_latest_failed_build(self, job_url: str) -> Optional[str]:
        """
        Get the latest failed build URL for a Jenkins job using Jenkins API

        Args:
            job_url: Job URL (e.g., http://ci-master.labs.microstrategy.com:8011/.../Library_ColorPalette/)

        Returns:
            Latest failed build URL or None
        """
        logger.info(f"Getting latest failed build: {job_url}")

        # Use PageAnalyzer with Jenkins API (most reliable method)
        username = self.credentials.username if self.credentials else None
        password = self.credentials.password if self.credentials else None

        failed_build_url = PageAnalyzer.find_latest_failed_build(
            base_url=job_url,
            username=username,
            password=password
        )

        if failed_build_url:
            logger.info(f"Found last failed build: {failed_build_url}")
        else:
            logger.warning(f"No failed build found for {job_url}")

        return failed_build_url

    async def check_report_availability(self, build_url: str) -> Dict[str, Optional[str]]:
        """
        Check which test reports are available for a build using BeautifulSoup

        Args:
            build_url: Build URL (e.g., http://ci-master.labs.microstrategy.com:8011/.../622/)

        Returns:
            Dictionary of available report URLs (priority: ExtentReport > Allure > HTML)
        """
        logger.info(f"Checking report availability: {build_url}")

        # Fetch and parse the build page
        soup = await self._fetch_and_parse(build_url)
        if not soup:
            return {'extent': None, 'allure': None, 'html': None}

        # Use PageAnalyzer to find report URLs
        report_urls = PageAnalyzer.find_report_urls(soup, build_url)

        logger.info(f"Available reports: {report_urls}")
        return report_urls

    async def extract_failed_tests_from_extent_report(self, report_url: str) -> List[TestCase]:
        """
        Extract failed test cases from ExtentReport using BeautifulSoup

        Args:
            report_url: ExtentReport URL

        Returns:
            List of failed test cases with screenshot information
        """
        logger.info(f"Extracting from ExtentReport: {report_url}")
        report_url_iframe = report_url + "/newReportVersion2.0.html"

        soup = await self._fetch_and_parse(report_url_iframe)
        if not soup:
            logger.error(f"Failed to fetch/parse ExtentReport: {report_url}")
            return []

        # # Check if ExtentReport uses iframe
        # iframe = soup.find('iframe')
        # if iframe and iframe.get('src'):
        #     iframe_url = urljoin(report_url, iframe['src'])
        #     logger.info(f"ExtentReport uses iframe, fetching: {iframe_url}")
        #     soup = await self._fetch_and_parse(iframe_url)
        #     if not soup:
        #         logger.error(f"Failed to fetch/parse iframe content: {iframe_url}")
        #         return []
        #     # Update report_url to iframe URL for relative link resolution
        #     report_url = iframe_url

        # Use PageAnalyzer to find failed tests
        failed_test_data = PageAnalyzer.find_failed_tests_in_extent_report(
            soup, report_url)
        # test_id should be the job build number in the url
        job_build_number = PageAnalyzer.extract_job_build_number(report_url)

        failed_tests = []
        for test_data in failed_test_data:
            try:
                # Create ImageModel objects for each mismatch image
                images = []
                mismatch_images = test_data.get('mismatch_images', [])

                for mismatch_url in mismatch_images:
                    screenshot_name = self._extract_screenshot_name(mismatch_url)
                    image_model = ImageModel(
                        screenshot_name=screenshot_name,
                        mismatch_image_url=mismatch_url
                    )
                    images.append(image_model)

                # Determine test result: if no images, mark as FAIL (likely false positive pass)
                # If images exist, use the original status from test_data
                if not images:
                    match_result = 'FAIL'
                    compare_result = 'FAIL'
                    logger.warning(f"Test '{test_data['test_name']}' has no mismatch images - marking as FAIL (likely passed is false)")
                else:
                    match_result = test_data['status'].upper()
                    compare_result = test_data['status'].upper()

                test_case = TestCase(
                    test_id=job_build_number,
                    scenario=test_data['test_name'],
                    test_url=report_url,
                    match_result=match_result,
                    compare_result=compare_result,
                    images=images,  # Empty list if no mismatch images
                    report_type=ReportType.EXTENT_REPORT
                )

                failed_tests.append(test_case)

                if images:
                    logger.info(f"Extracted {test_data['status']} test: {test_data['test_name']} "
                                f"with {len(mismatch_images)} mismatch images")
                else:
                    logger.info(f"Extracted test: {test_data['test_name']} with no mismatch images (marked as FAIL)")

            except Exception as e:
                logger.error(
                    f"Error creating TestCase for {test_data.get('test_name', 'unknown')}: {e}")
                logger.error(f"test_data structure: {test_data}")
                logger.error(f"Exception type: {type(e).__name__}, {str(e)}", exc_info=True)
                continue

        logger.info(
            f"Extracted {len(failed_tests)} failed tests from ExtentReport")
        return failed_tests

    async def extract_failed_tests_from_html_report(self, report_url: str) -> List[TestCase]:
        """
        Extract failed test cases from HTML Report (Screen Mismatch List) using BeautifulSoup

        Args:
            report_url: HTML Report URL

        Returns:
            List of failed test cases
        """
        logger.info(f"Extracting from HTML Report: {report_url}")
        iframe_url = report_url + "/index.html"

        soup = await self._fetch_and_parse(iframe_url)
        if not soup:
            logger.error(f"Failed to fetch/parse HTML Report: {iframe_url}")
            return []

        failed_tests = []
        job_build_number = PageAnalyzer.extract_job_build_number(report_url)

        try:
            # Look for carousel with test items
            carousel_inner = soup.find('div', class_='carousel-inner')

            if carousel_inner:
                # Find all test items
                items = carousel_inner.find_all('div', class_='item')
                logger.info(f"Found {len(items)} test items in carousel")
                output = defaultdict(dict)

                for item in items:
                    try:
                        # Extract test name from first img tag's src (e.g., "baselines/T01_VizMenu/xxx.png" -> "T01_VizMenu")
                        first_img = item.find('img')
                        if not first_img:
                            continue
                        img_src = first_img.get('src', '')
                        src_parts = img_src.split('/')
                        if len(src_parts) < 2:
                            continue
                        test_name = src_parts[1]  # Get 2nd item (e.g., T01_VizMenu)
                        if not test_name:
                            continue
                        output[test_name] = {
                            'baseline_url': [], 'output_url': [], 'failure_url': []}

                        # Find all images in this item
                        images = item.find_all('img')

                        baseline_url = None
                        output_url = None
                        failure_url = None

                        # Parse images based on their src paths
                        for img in images:
                            src = img.get('src', '')

                            if 'baselines/' in src:
                                baseline_url = urljoin(iframe_url, src)
                            elif 'output/' in src:
                                output_url = urljoin(iframe_url, src)
                            elif 'failures/' in src:
                                failure_url = urljoin(iframe_url, src)

                        # Create test case if failure image exists (indicating a failed test)
                        if failure_url:
                            output[test_name]['baseline_url'].append(
                                baseline_url)
                            output[test_name]['output_url'].append(output_url)
                            output[test_name]['failure_url'].append(
                                failure_url)
                            # test_case = TestCase(
                            #     test_id=test_name,
                            #     scenario=test_name,
                            #     screenshot_name=test_name,
                            #     test_url=iframe_url,
                            #     match_result='FAIL',
                            #     compare_result='FAIL',
                            #     baseline_image_url=baseline_url,
                            #     current_image_url=output_url,
                            #     mismatch_image_url=[failure_url] if failure_url else [],
                            #     report_type=ReportType.HTML_REPORT
                            # )
                            # failed_tests.append(test_case)
                            logger.info(f"Found failed test: {test_name} "
                                        f"(baseline: {bool(baseline_url)}, "
                                        f"output: {bool(output_url)}, "
                                        f"failure: {bool(failure_url)})")
                    except Exception as e:
                        logger.warning(
                            f"Error parsing test item in HTML report: {e}")
                        continue
                for test_name, urls in output.items():
                    try:
                        # Create ImageModel objects - one for each set of baseline/current/mismatch
                        images = []

                        # Group images by index (since baseline_url, output_url, failure_url are parallel lists)
                        max_len = max(len(urls['baseline_url']), len(urls['output_url']), len(urls['failure_url']))

                        for i in range(max_len):
                            baseline_url = urls['baseline_url'][i] if i < len(urls['baseline_url']) else None
                            current_url = urls['output_url'][i] if i < len(urls['output_url']) else None
                            mismatch_url = urls['failure_url'][i] if i < len(urls['failure_url']) else None

                            # Extract screenshot name from any available URL
                            screenshot_name = self._extract_screenshot_name(
                                mismatch_url or current_url or baseline_url or f"{test_name}_{i}.png"
                            )

                            image_model = ImageModel(
                                screenshot_name=screenshot_name,
                                baseline_image_url=baseline_url,
                                current_image_url=current_url,
                                mismatch_image_url=mismatch_url
                            )
                            images.append(image_model)

                        test_case = TestCase(
                            test_id=job_build_number,
                            scenario=test_name,
                            test_url=iframe_url,
                            match_result='FAIL',
                            compare_result='FAIL',
                            images=images,
                            report_type=ReportType.HTML_REPORT
                        )
                        failed_tests.append(test_case)

                    except Exception as e:
                        logger.warning(f"Error parsing test item: {e}")
                        continue

        except Exception as e:
            logger.error(f"Error extracting from HTML report: {e}")

        logger.info(
            f"Extracted {len(failed_tests)} failed tests from HTML report")
        return failed_tests

    async def extract_failed_tests_from_allure_report(self, report_url: str) -> List[TestCase]:
        """
        Extract failed test cases from Allure Report using BeautifulSoup

        Args:
            report_url: Allure Report URL

        Returns:
            List of failed test cases
        """
        logger.info(f"Extracting from Allure Report: {report_url}")

        soup = await self._fetch_and_parse(report_url)
        if not soup:
            logger.error(f"Failed to fetch/parse Allure Report: {report_url}")
            return []

        failed_tests = []

        # TODO: Implement Allure Report parsing logic
        # Allure reports are often SPA (Single Page Applications)
        # May need special handling for:
        # 1. JavaScript-rendered content (might need API endpoints)
        # 2. Navigate through test suites (via JSON data files)
        # 3. Find failed tests with screenshot attachments
        # 4. Extract external links (like http://10.23.33.4:3000/...)

        logger.warning("Allure Report parsing not yet fully implemented")
        return failed_tests

    async def get_screenshot_urls(
        self,
        test_case: TestCase
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Extract baseline/current screenshot URLs from test detail page

        Args:
            test_case: Test case with test_url

        Returns:
            Tuple of (baseline_image_url, current_image_url)
        """
        logger.info(f"Getting screenshot URLs for test: {test_case.test_id}")

        soup = await self._fetch_and_parse(test_case.test_url)
        if not soup:
            logger.error(
                f"Failed to fetch test detail page: {test_case.test_url}")
            return None, None

        baseline_url = None
        current_url = None

        try:
            # Strategy: Find baseline and current image elements
            # This is highly dependent on report structure

            # Find baseline image (check alt attribute first, then title)
            baseline_img = soup.find(
                'img', {'alt': lambda x: x and 'baseline' in x.lower()})
            if not baseline_img:
                baseline_img = soup.find(
                    'img', {'title': lambda x: x and 'baseline' in x.lower()})

            # Find current/actual image (check alt attribute first, then title)
            current_img = soup.find(
                'img', {'alt': lambda x: x and 'current' in x.lower()})
            if not current_img:
                current_img = soup.find(
                    'img', {'title': lambda x: x and 'actual' in x.lower()})

            if baseline_img and 'src' in baseline_img.attrs:
                baseline_url = baseline_img['src']
                # Make absolute URL if relative
                if not baseline_url.startswith('http'):
                    base_url = '/'.join(test_case.test_url.split('/')[:3])
                    baseline_url = base_url + '/' + baseline_url.lstrip('/')
                logger.info(f"Found baseline image: {baseline_url}")

            if current_img and 'src' in current_img.attrs:
                current_url = current_img['src']
                # Make absolute URL if relative
                if not current_url.startswith('http'):
                    base_url = '/'.join(test_case.test_url.split('/')[:3])
                    current_url = base_url + '/' + current_url.lstrip('/')
                logger.info(f"Found current image: {current_url}")

        except Exception as e:
            logger.error(f"Error extracting screenshot URLs: {e}")

        return baseline_url, current_url

    async def scrape_test_report(
        self,
        view_url: str,
        max_jobs: int = None
    ) -> List[TestCase]:
        """
        Main orchestration method: scrape entire Jenkins view and extract failed tests

        Workflow:
        1. Check if URL is a view or job
        2. Scrape Jenkins view to get failed jobs (or use single job if it's a job URL)
        3. For each failed job, get latest failed build
        4. Check available report types
        5. Extract failed tests from available reports
        6. Capture screenshot elements

        Args:
            view_url: Jenkins view URL or job URL
            max_jobs: Maximum number of jobs to process (None = all)

        Returns:
            List of all failed test cases with screenshot references
        """
        logger.info(f"Starting test report scraping: {view_url}")

        # Step 0: Check if the URL is a view or job
        username = self.credentials.username if self.credentials else ''
        password = self.credentials.password if self.credentials else ''
        url_type = PageAnalyzer.check_jenkins_url_type(view_url, username, password)

        # Step 1: Get all failed jobs from view or create single job info
        if url_type == 'job':
            # It's a job URL, create JobInfo directly
            job_name = view_url.rstrip('/').split('/')[-1]
            failed_jobs = [JobInfo(
                job_name=job_name,
                job_url=view_url,
                status='FAILURE'
            )]
            logger.info(f"Direct job URL detected: {job_name}")
        else:
            # It's a view URL or unknown, try to scrape as view
            failed_jobs = await self.scrape_jenkins_view(view_url, username, password)

        if max_jobs:
            failed_jobs = failed_jobs[:max_jobs]

        all_failed_tests = []

        # Step 2-5: Process each failed job
        for job in failed_jobs:
            try:
                logger.info(f"Processing job: {job.job_name}")

                # Get latest failed build
                build_url = await self.get_latest_failed_build(job.job_url)
                if not build_url:
                    logger.warning(f"No failed build found for {job.job_name}")
                    continue
                job.last_failed_build = int(
                    build_url.rstrip('/').split('/')[-1])
                job.last_failed_url = build_url

                # Check available reports
                reports = await self.check_report_availability(build_url)

                # Extract tests from available reports (priority order)
                failed_tests = []

                if reports['extent']:
                    failed_tests = await self.extract_failed_tests_from_extent_report(
                        reports['extent']
                    )

                if not failed_tests and reports['html']:
                    failed_tests = await self.extract_failed_tests_from_html_report(
                        reports['html']
                    )

                if not failed_tests and reports['allure']:
                    failed_tests = await self.extract_failed_tests_from_allure_report(
                        reports['allure']
                    )

                # Add job context to test cases
                for test in failed_tests:
                    test.scenario = f"{job.job_name}/{test.scenario}"
                    test.group_name = job.job_name  # Set group name for grouping

                all_failed_tests.extend(failed_tests)
                logger.info(
                    f"Extracted {len(failed_tests)} failed tests from {job.job_name}")

            except Exception as e:
                logger.error(f"Error processing job {job.job_name}: {e}")
                continue

        self.failed_tests = all_failed_tests
        logger.info(f"Total failed tests extracted: {len(all_failed_tests)}")
        return all_failed_tests

    async def scrape_test_report_grouped(
        self,
        view_url: str,
        max_jobs: int = None
    ) -> List['TestGroup']:
        """
        Scrape test reports and return grouped by CI job

        Enhanced to handle:
        - View URLs (existing): scrapes all failed jobs from view
        - Job URLs with build (NEW): directly extracts report, skips finding last failed build
        - Build URLs (NEW): extracts downstream failed jobs, processes each

        Args:
            view_url: Jenkins view/job/build URL
            max_jobs: Maximum number of jobs to process (None = all)

        Returns:
            List of TestGroup objects, each containing test cases from a CI job
        """
        from qm_app.services.visual_diff.data_model import TestGroup

        logger.info(f"Starting grouped test report scraping: {view_url}")

        # Step 0: Check URL type (view, job, or build)
        username = self.credentials.username if self.credentials else None
        password = self.credentials.password if self.credentials else None
        url_type = PageAnalyzer.check_jenkins_url_type(view_url, username, password)

        # Handle different URL types
        if url_type == 'build':
            # NEW: It's a build URL - extract downstream failed jobs and check report directly
            logger.info("Build URL detected, checking report and extracting downstream failed jobs...")

            # Get downstream failed jobs (already JobInfo objects)
            failed_jobs = PageAnalyzer.get_failed_downstream_jobs(
                view_url, username, password
            )
            logger.info(f"Found {len(failed_jobs)} downstream failed jobs")

        elif url_type == 'job':
            # It's a job URL - check if it contains a build number
            url_parts = view_url.rstrip('/').split('/')
            build_number = None

            # Check if last part is a number (build number)
            if url_parts[-1].isdigit():
                build_number = url_parts[-1]
                # Reconstruct job URL without build number
                job_url = '/'.join(url_parts[:-1]) + '/'
                job_name = url_parts[-2]

                logger.info(f"Job URL with build number detected: {job_name} #{build_number}")

                # Create JobInfo with pre-determined build
                job_info = JobInfo(
                    job_name=job_name,
                    job_url=job_url,
                    status='FAILURE',
                    last_failed_build=int(build_number),
                    last_failed_url=view_url
                )
                failed_jobs = [job_info]

            else:
                # Regular job URL without build number
                job_name = url_parts[-1]
                failed_jobs = [JobInfo(
                    job_name=job_name,
                    job_url=view_url,
                    status='FAILURE'
                )]
                logger.info(f"Direct job URL detected: {job_name}")

        else:
            # It's a view URL or unknown, try to scrape as view
            failed_jobs = await self.scrape_jenkins_view(view_url, username, password)

        if max_jobs:
            failed_jobs = failed_jobs[:max_jobs]

        test_groups = []

        # Step 2-5: Process each failed job
        for job in failed_jobs:
            try:
                logger.info(f"Processing job: {job.job_name}")

                # Get latest failed build (skip if we already have build info from pre-determined build number)
                if not job.last_failed_url:
                    build_url = await self.get_latest_failed_build(job.job_url)
                    if not build_url:
                        logger.warning(f"No failed build found for {job.job_name}")
                        continue
                    job.last_failed_build = int(
                        build_url.rstrip('/').split('/')[-1])
                    job.last_failed_url = build_url
                else:
                    build_url = job.last_failed_url
                    logger.info(f"Using pre-determined build: {build_url}")

                # Check available reports
                reports = await self.check_report_availability(build_url)

                # Extract tests from available reports (priority order)
                failed_tests = []
                report_type = None

                if reports['extent']:
                    failed_tests = await self.extract_failed_tests_from_extent_report(
                        reports['extent']
                    )
                    report_type = ReportType.EXTENT_REPORT

                if not failed_tests and reports['html']:
                    failed_tests = await self.extract_failed_tests_from_html_report(
                        reports['html']
                    )
                    report_type = ReportType.HTML_REPORT

                if not failed_tests and reports['allure']:
                    failed_tests = await self.extract_failed_tests_from_allure_report(
                        reports['allure']
                    )
                    report_type = ReportType.ALLURE_REPORT

                # Add job context to test cases
                for test in failed_tests:
                    test.scenario = f"{job.job_name}/{test.scenario}"
                    test.group_name = job.job_name

                # Create test group
                if failed_tests:
                    test_group = TestGroup(
                        group_name=job.job_name,
                        group_url=build_url,
                        test_cases=failed_tests,
                        report_type=report_type or ReportType.UNKNOWN
                    )
                    test_groups.append(test_group)
                    logger.info(
                        f"Created test group '{job.job_name}' with {len(failed_tests)} tests")
                else:
                    logger.warning(
                        f"No failed tests extracted for job '{job.job_name}' - skipping test group creation")

            except Exception as e:
                logger.error(f"Error processing job {job.job_name}: {e}")
                continue

        logger.info(f"Total jobs processed: {len(failed_jobs)}")
        logger.info(f"Total test groups created: {len(test_groups)}")
        logger.info(f"Jobs skipped: {len(failed_jobs) - len(test_groups)}")
        logger.info(f"Total tests: {sum(len(g.test_cases) for g in test_groups)}")
        return test_groups


# Example usage
async def main():
    """Example usage of VisualDiffWebScraper"""

    # Jenkins credentials (use API token for password)
    credentials = JenkinsCredentials(
        username="",
        password=""  # Get from Jenkins: User -> Configure -> API Token
    )

    # Jenkins SNOW_JOBS view
    view_url = "http://tec-l-1081462.labs.microstrategy.com:8080/view/Viz_NGM/job/testNGM.T515_NGM_XFunction_Boxplot/312/"
    # view_url = "http://tec-l-1081462.labs.microstrategy.com:8080/view/Viz_NGM/"
    # view_url = "http://ci-master.labs.microstrategy.com:8011/view/SNOW_JOBS/job/Library_Phone_AcceptanceTest/"

    async with VisualDiffWebScraper(
        base_url=view_url,
        credentials=credentials,
    ) as scraper:
        # Scrape all failed tests
        failed_tests = await scraper.scrape_test_report_grouped(view_url)

        # print(f"\nFound {len(failed_tests)} failed test cases:")
        # for test in failed_tests[:10]:  # Show first 10
        #     print(
        #         f"  - {test.test_id}: {test.scenario} / {test.screenshot_name}")

        # Capture screenshots for first test
        if failed_tests:
            converter = ImageURLConverter(
                # credentials=credentials,
                concurrency_limit=5
            )
            # updated_test_case = await converter.convert_test_case_images(failed_tests[0])
            updated_test_case = await converter.convert_batch_group_images(failed_tests)
            print("\nConverted screenshots for test case")

            # Create processor
            processor = ImageProcessor(
                concurrency_limit=3
            )

            # Process single test case
            # result = await processor.process_test_case(updated_test_case[0])
            result = await processor.process_test_groups(updated_test_case)
            print(result)

            service = ReportGeneratorService()
            report_url = view_url
            # report_date = "2024-06-20"
            try:
                return await service.summarize_and_classify_grouped_results(
                    group_analysis_results=result,
                    report_url=report_url,
                    # report_date=report_date,
                )
            finally:
                await service.close()

if __name__ == "__main__":
    # Setup Django settings for standalone execution
    asyncio.run(main())
