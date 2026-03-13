"""
Visual Diff Analyzer - Page Analyzer
Intelligent page structure detection and parsing using BeautifulSoup4
Provides specialized parsing functions for Jenkins CI pages
"""

import requests
from typing import List, Optional, Dict
from urllib.parse import urljoin
from bs4 import BeautifulSoup

from ..data_model import ReportType, JobInfo

from qm_app.utils.logger import app_logger as logger


class PageAnalyzer:
    """
    Page structure analyzer for Jenkins CI pages
    Provides methods to extract job links, failed builds, and report URLs
    Uses BeautifulSoup4 for HTML parsing
    """

    # def __init__(self, use_llm_fallback: bool = True):
    #     self.use_llm_fallback = use_llm_fallback

    @staticmethod
    def check_jenkins_url_type(url: str, username: Optional[str] = '',
                               password: Optional[str] = '', timeout: int = 10) -> str:
        """
        Check if a Jenkins URL is a job, view, or build link using Jenkins API

        Args:
            url: Jenkins URL to check
            username: Jenkins username (optional)
            password: Jenkins API token (optional)
            timeout: Request timeout in seconds

        Returns:
            'build', 'job', 'view', or 'unknown'
        """
        try:
            # Ensure URL ends with /
            jenkins_url = url if url.endswith('/') else url + '/'

            # Add /api/json to get JSON response
            api_url = f"{jenkins_url}api/json"

            # Make API request with optional authentication
            auth = (username, password) if username and password else None
            response = requests.get(api_url, auth=auth, timeout=timeout)

            if response.status_code == 200:
                data = response.json()
                class_type = data.get('_class', '')

                logger.debug(f"Jenkins URL type check: {url} -> _class: {class_type}")

                # Check for build types (most specific, check first)
                if any(build_type in class_type for build_type in [
                    'Build', 'WorkflowRun', 'FreeStyleBuild', 'MatrixRun', 'MatrixBuild'
                ]):
                    logger.info(f"Detected as Jenkins build: {url}")
                    return 'build'

                # Check for view types
                if 'View' in class_type:  # e.g., 'hudson.model.ListView', 'hudson.model.AllView'
                    logger.info(f"Detected as Jenkins view: {url}")
                    return 'view'

                # Check for job/project types
                elif any(job_type in class_type for job_type in [
                    'Job', 'Project', 'WorkflowJob', 'FreeStyleProject',
                    'MatrixProject', 'MultiJobProject'
                ]):
                    logger.info(f"Detected as Jenkins job: {url}")
                    return 'job'

                # Additional field-based detection
                if 'jobs' in data:
                    logger.info(f"Detected as Jenkins view (has 'jobs' field): {url}")
                    return 'view'
                elif 'result' in data or 'building' in data:
                    logger.info(f"Detected as Jenkins build (has 'result'/'building' field): {url}")
                    return 'build'
                elif 'builds' in data or 'lastBuild' in data:
                    logger.info(f"Detected as Jenkins job (has 'builds' field): {url}")
                    return 'job'

            elif response.status_code == 403:
                logger.warning(f"API access forbidden (403) for {url} - authentication may be required")
            elif response.status_code == 404:
                logger.warning(f"API endpoint not found (404) for {url}")
            else:
                logger.warning(f"API request failed with status {response.status_code} for {url}")

        except requests.RequestException as e:
            logger.warning(f"API request failed for {url}: {e}")
        except Exception as e:
            logger.warning(f"Error checking URL type for {url}: {e}")

        logger.warning(f"Could not determine Jenkins URL type for {url}, returning 'unknown'")
        return 'unknown'

    @staticmethod
    def extract_job_build_number(url: str) -> str:
        """
        Extract job build number from Jenkins URL

        Args:
            url: Jenkins URL (e.g., "http://ci-master.labs.microstrategy.com:8011/job/MyJob/123/")

        Returns:
            Build number as string (e.g., "123"), or "unknown" if not found
        """
        try:
            # Remove trailing slash and split by '/'
            url_parts = url.rstrip('/').split('/')

            # Look for numeric build number in URL
            # Build numbers are typically after 'job' or before report paths
            for part in reversed(url_parts):
                if part.isdigit():
                    logger.debug(f"Extracted build number '{part}' from URL: {url}")
                    return part

            logger.warning(f"Could not extract build number from URL: {url}")
            return "unknown"

        except Exception as e:
            logger.warning(f"Error extracting build number from URL {url}: {e}")
            return "unknown"

    @staticmethod
    def _process_interrupted_build_action(actions_list: List[Dict], base_jenkins_url: str) -> List['JobInfo']:
        """
        Process InterruptedBuildAction causes to extract failed downstream jobs

        Args:
            actions_list: List of action dictionaries from Jenkins API response
            base_jenkins_url: Base Jenkins URL (e.g., "http://jenkins:8080/")

        Returns:
            List of JobInfo objects for failed downstream jobs
        """
        import re
        from qm_app.services.visual_diff.data_model import JobInfo

        failed_jobs = []

        for action in actions_list:
            if not isinstance(action, dict):
                continue

            action_class = action.get('_class', '')

            # Check for InterruptedBuildAction which contains failure causes
            if 'InterruptedBuildAction' in action_class:
                causes = action.get('causes', [])
                logger.info(f"Found InterruptedBuildAction with {len(causes)} causes")

                for cause in causes:
                    if not isinstance(cause, dict):
                        continue

                    # Check for DownstreamFailureCause
                    cause_class = cause.get('_class', '')
                    if 'DownstreamFailureCause' in cause_class:
                        short_desc = cause.get('shortDescription', '')

                        # Parse shortDescription format:
                        # "testGM.GM_T001_StaticRendering_RWD #315 completed with status FAILURE (propagate: false to ignore)"
                        if 'FAILURE' in short_desc:
                            # Extract job name and build number
                            # Pattern: "JobName #BuildNumber completed with status FAILURE"
                            match = re.match(r'(.+?)\s+#(\d+)\s+completed with status FAILURE', short_desc)

                            if match:
                                job_name = match.group(1).strip()
                                build_number = match.group(2)

                                # Construct job URL from job name
                                # Pattern: "testGM.GM_T001_StaticRendering_RWD"
                                # -> http://jenkins/job/testGM.GM_T001_StaticRendering_RWD/
                                job_url = f"{base_jenkins_url}job/{job_name}/"

                                # Construct full build URL
                                build_url_full = f"{job_url}{build_number}/"

                                # Create JobInfo object
                                job_info = JobInfo(
                                    job_name=job_name,
                                    job_url=job_url,
                                    status='FAILURE',
                                    last_failed_build=int(build_number),
                                    last_failed_url=build_url_full
                                )
                                failed_jobs.append(job_info)

                                logger.debug(f"Found failed downstream job: {job_name} #{build_number}")

        return failed_jobs

    @staticmethod
    def get_failed_downstream_jobs(build_url: str, username: Optional[str] = None,
                                   password: Optional[str] = None,
                                   timeout: int = 10) -> List['JobInfo']:
        """
        Get all FAILED downstream jobs from a pipeline build using Jenkins API
        Uses InterruptedBuildAction causes for simple and reliable extraction

        Args:
            build_url: Pipeline build URL
            username: Jenkins username (optional)
            password: Jenkins API token (optional)
            timeout: Request timeout in seconds

        Returns:
            List of JobInfo objects with job name, job URL, build number, and build URL
        """
        failed_jobs = []

        try:
            # Ensure URL ends with /
            url = build_url if build_url.endswith('/') else build_url + '/'

            # Make API request with optional authentication
            auth = (username, password) if username and password else None

            # Get build data with actions - focus on InterruptedBuildAction
            api_url = f"{url}api/json?tree=actions[_class,causes[shortDescription]]"
            response = requests.get(api_url, auth=auth, timeout=timeout)

            if response.status_code == 200:
                data = response.json()

                # Extract base Jenkins URL for constructing job URLs
                url_parts = url.rstrip('/').split('/')
                base_jenkins_url = '/'.join(url_parts[:3]) + '/'  # http://host:port/

                # Process InterruptedBuildAction to extract failed jobs
                actions_list = data.get('actions', [])
                failed_jobs = PageAnalyzer._process_interrupted_build_action(actions_list, base_jenkins_url)

                if failed_jobs:
                    logger.info(f"Found {len(failed_jobs)} failed downstream jobs from InterruptedBuildAction")
                else:
                    logger.info("No failed downstream jobs found in InterruptedBuildAction, return job link directly")
                    job_name = url_parts[-2] if len(url_parts) >= 2 else 'unknown'
                    build_number = url_parts[-1] if len(url_parts) >= 2 else 'unknown'
                    job_url = f"{base_jenkins_url}job/{job_name}/"
                    failed_jobs.append(JobInfo(
                        job_name=job_name,
                        job_url=job_url,
                        status='FAILURE',
                        last_failed_build=int(build_number),
                        last_failed_url=build_url
                    ))

            elif response.status_code == 403:
                logger.warning("API access forbidden (403) - authentication may be required")
            elif response.status_code == 404:
                logger.warning("API endpoint not found (404)")
            else:
                logger.warning(f"API request failed with status {response.status_code}")

        except requests.RequestException as e:
            logger.warning(f"API request failed for {build_url}: {e}")
        except Exception as e:
            logger.warning(f"Error getting failed downstream jobs from {build_url}: {e}")
            logger.exception("Full traceback:")

        return failed_jobs

    @staticmethod
    def find_child_jobs_from_api(base_url: str, username: Optional[str] = None,
                                 password: Optional[str] = None, timeout: int = 10) -> List[str]:
        """
        Find all failed child job links from a Jenkins view using Jenkins API

        Args:
            base_url: Jenkins view URL
            username: Jenkins username (optional)
            password: Jenkins API token (optional)
            timeout: Request timeout in seconds

        Returns:
            List of absolute job URLs for failed jobs found in the view
        """
        job_links = []

        try:
            # Ensure URL ends with /
            view_url = base_url if base_url.endswith('/') else base_url + '/'

            # Jenkins API endpoint to get all jobs in the view with their status
            # tree parameter filters the response to only include necessary fields
            api_url = f"{view_url}api/json?tree=jobs[name,url,color]"

            # Make API request with optional authentication
            auth = (username, password) if username and password else None
            response = requests.get(api_url, auth=auth, timeout=timeout)

            if response.status_code == 200:
                data = response.json()

                # Iterate through jobs and find failed ones
                # Failed jobs have color='red' or color='red_anime' (if currently building)
                for job in data.get('jobs', []):
                    color = job.get('color', '')
                    job_url = job.get('url', '')
                    job_name = job.get('name', '')

                    # Check if job is in failed state
                    # 'red' = failed, 'red_anime' = currently building but last build failed
                    if 'red' in color.lower():
                        if job_url:
                            job_links.append(job_url)
                            logger.debug(f"Found failed job via API: {job_name} -> {job_url}")

                logger.info(f"Found {len(job_links)} failed jobs in view via API")

            elif response.status_code == 403:
                logger.warning("API access forbidden (403) - authentication may be required")
            elif response.status_code == 404:
                logger.warning("API endpoint not found (404)")
            else:
                logger.warning(f"API request failed with status {response.status_code}")

        except requests.RequestException as e:
            logger.warning(f"API request failed for {base_url}: {e}")
        except Exception as e:
            logger.warning(f"Error finding child jobs via API for {base_url}: {e}")

        return job_links

    @staticmethod
    def find_child_jobs(soup: BeautifulSoup, base_url: str) -> List[str]:
        """
        Find all failed child job links from a Jenkins view page

        Args:
            soup: Parsed HTML content from Jenkins view page
            base_url: Base URL for resolving relative links

        Returns:
            List of absolute job URLs for failed jobs found in the view
        """
        job_links = []

        # Jenkins view pages have job table with id="projectstatus"
        project_table = soup.find('table', {'id': 'projectstatus'})
        if not project_table:
            logger.warning("Could not find project status table on view page")
            return job_links

        # # Find tbody element which contains all job rows
        # tbody = project_table.find('tbody')
        # if not tbody:
        #     logger.warning("Could not find tbody in project status table")
        #     return job_links

        # Each job is a row in the table
        # Link structure: <tr id="job_JobName" class=" job-status-red"><td>...</td></tr>
        all_rows = project_table.find_all('tr')
        for row in all_rows:
            # Check if the row has the job-status-red class (failed jobs)
            row_classes = row.get('class', [])
            if 'job-status-red' not in row_classes:
                continue

            # Find the cell containing the job link (usually the 3rd td after status icons)
            # Look for <a> tag with class "model-link" which contains the job link
            job_link = row.find('a', {'class': 'model-link'})
            if job_link and job_link.get('href'):
                href = job_link['href']
                # Convert relative URL to absolute
                absolute_url = urljoin(base_url, href)
                job_links.append(absolute_url)
                logger.debug(f"Found failed job: {job_link.get_text(strip=True)} -> {absolute_url}")

        logger.info(f"Found {len(job_links)} failed jobs in view")
        return job_links

    @staticmethod
    def _find_failed_build_from_api(base_url: str, username: Optional[str] = None,
                                    password: Optional[str] = None, timeout: int = 10) -> Optional[str]:
        """
        Method 0: Use Jenkins API to find the latest failed build (most reliable)
        API endpoint: {job_url}/api/json?tree=builds[number,result,url]{0,50}

        Args:
            base_url: Jenkins job URL
            username: Jenkins username (optional, for authenticated requests)
            password: Jenkins API token or password (optional)
            timeout: Request timeout in seconds

        Returns:
            URL of the first failed build found, or None if not found
        """
        try:
            # Ensure base_url ends with /
            job_url = base_url if base_url.endswith('/') else base_url + '/'

            # Jenkins API endpoint to get recent builds with their status
            api_url = f"{job_url}api/json?tree=builds[number,result,url]{{0,50}}"

            # Make API request with optional authentication
            auth = (username, password) if username and password else None
            response = requests.get(api_url, auth=auth, timeout=timeout)

            if response.status_code == 200:
                data = response.json()

                # Find the first failed build
                for build in data.get('builds', []):
                    if build.get('result') == 'FAILURE':
                        build_url = build.get('url')
                        if build_url:
                            logger.info(f"Found failed build via API: #{build['number']} - {build_url}")
                            return build_url

                logger.debug("No failed builds found via API")
            elif response.status_code == 403:
                logger.warning("API access forbidden (403) - authentication may be required")
            elif response.status_code == 404:
                logger.warning("API endpoint not found (404)")
            else:
                logger.warning(f"API request failed with status {response.status_code}")

        except requests.RequestException as e:
            logger.debug(f"API request failed: {e}")
        except Exception as e:
            logger.debug(f"Error in API-based failed build search: {e}")

        return None

    @staticmethod
    def find_latest_failed_build(base_url: str,
                                 username: Optional[str] = None,
                                 password: Optional[str] = None) -> Optional[str]:
        """
        Find the latest failed build URL from a Jenkins job page

        Args:
            soup: Parsed HTML content from Jenkins job page
            base_url: Base URL for resolving relative links
            username: Jenkins username for API authentication (optional)
            password: Jenkins API token or password (optional)
            use_api: Whether to try Jenkins API first (default: True)

        Returns:
            URL of the latest failed build, or None if not found
        """
        # Try Method 0: Use Jenkins API (most reliable, if enabled)

        failed_build_url = PageAnalyzer._find_failed_build_from_api(
            base_url, username, password
        )
        if failed_build_url:
            return failed_build_url

        logger.warning("Could not find latest failed build on job page")
        return None

    @staticmethod
    def detect_report_type(soup: BeautifulSoup, page_url: str) -> ReportType:
        """
        Detect test report type from page content and URL

        Args:
            soup: Parsed HTML content from report page
            page_url: URL of the report page

        Returns:
            Detected report type (EXTENT_REPORT, HTML_REPORT, ALLURE_REPORT, or UNKNOWN)
        """
        # Rule-based detection using URL patterns (fast path)
        url_lower = page_url.lower()

        if 'extentreport' in url_lower or 'extent' in url_lower:
            return ReportType.EXTENT_REPORT

        if 'html_20report' in url_lower or 'htmlreport' in url_lower:
            return ReportType.HTML_REPORT

        if 'allure' in url_lower:
            return ReportType.ALLURE_REPORT

        # Check page content for report type indicators
        page_text = soup.get_text().lower()

        # ExtentReport signatures: specific CSS classes and elements
        if soup.find(class_=['extent-dashboard', 'extent-logo']) or soup.find(id='extent-report'):
            return ReportType.EXTENT_REPORT

        # Allure signatures: specific CSS classes
        if soup.find(class_=lambda x: x and 'allure' in x.lower()):
            return ReportType.ALLURE_REPORT

        # HTML Report signatures: look for "Screen Mismatch List" or "String Mismatch List"
        if 'screen mismatch list' in page_text or 'string mismatch list' in page_text:
            return ReportType.HTML_REPORT

        logger.warning(f"Could not detect report type from URL or content: {page_url}")
        return ReportType.UNKNOWN

    @staticmethod
    def find_report_urls(soup: BeautifulSoup, base_url: str) -> Dict[str, Optional[str]]:
        """
        Find test report URLs from a Jenkins build page
        Priority: ExtentReport > Allure Report > HTML Report

        Args:
            soup: Parsed HTML content from Jenkins build page
            base_url: Base URL for resolving relative links

        Returns:
            Dictionary with keys 'extent', 'allure', 'html' containing found report URLs
        """
        report_urls = {
            'extent': None,
            'allure': None,
            'html': None
        }

        # Jenkins build pages have report links in left sidebar navigation
        # Look for links with specific text patterns
        all_links = soup.find_all('a', href=True)

        for link in all_links:
            href = link['href']
            text = link.get_text(strip=True).lower()

            # ExtentReport detection (highest priority)
            if 'extent' in text or 'extentreport' in href.lower():
                if not report_urls['extent']:
                    report_urls['extent'] = urljoin(base_url, href)

            # Allure Report detection (medium priority)
            elif 'allure' in text or 'allure' in href.lower():
                if not report_urls['allure']:
                    report_urls['allure'] = urljoin(base_url, href)

            # HTML Report detection (lowest priority)
            elif 'html' in text and 'report' in text:
                if not report_urls['html']:
                    report_urls['html'] = urljoin(base_url, href)
            elif 'html_20report' in href.lower() or 'htmlreport' in href.lower():
                if not report_urls['html']:
                    report_urls['html'] = urljoin(base_url, href)

        # Log what was found
        found_reports = [k for k, v in report_urls.items() if v]
        if found_reports:
            logger.info(f"Found report types: {', '.join(found_reports)}")
        else:
            logger.warning("No test reports found on build page")

        return report_urls

    @staticmethod
    def find_failed_tests_in_extent_report(soup: BeautifulSoup, report_url: str) -> List[Dict]:
        """
        Find all failed/fatal tests in ExtentReport and extract mismatch image URLs

        Args:
            soup: Parsed HTML content from ExtentReport page (may contain iframe)
            report_url: ExtentReport base URL for resolving relative links

        Returns:
            List of dictionaries with test information:
            {
                'test_name': str,
                'status': 'fail' or 'fatal',
                'mismatch_images': [str],  # URLs to mismatch images
                'timestamp': str,
                'details': str
            }
        """
        failed_tests = []

        # # ExtentReport often uses iframe to load the actual report
        # # Check if there's an iframe and get its src
        # iframe = soup.find('iframe')
        # if iframe and iframe.get('src'):
        #     iframe_url = urljoin(report_url, iframe['src'])
        #     logger.info(f"ExtentReport uses iframe: {iframe_url}")
        #     # Note: Caller needs to fetch and parse the iframe content separately
        #     # Return empty list here, as we need the iframe content to be fetched
        #     return []

        # Parse the ExtentReport HTML structure
        # Structure: Tests are in <li> elements with test info in nested divs
        # Failed tests have status indicators like 'fail' or 'fatal'

        # Find test list items
        test_items = soup.find_all('li', class_=lambda x: x and 'test' in str(x).lower() and ('error' in str(x).lower() or 'fail' in str(x).lower() or 'fatal' in str(x).lower()))

        for item in test_items:
            try:
                # Extract test name and status from the list item
                # Structure: <div><div>TestName</div><div>status</div></div>
                # test_info_div = item.find('div', recursive=False)
                # if not test_info_div:
                #     continue

                # divs = test_info_div.find_all('div', recursive=False)
                # if len(divs) < 2:
                #     continue

                test_name = item.find('span', class_='test-name').get_text(strip=True)
                status = item.find('span', class_='test-status').get_text(strip=True).lower()

                # Only process failed or fatal tests
                if status not in ['fail', 'fatal', 'error']:
                    continue

                logger.info(f"Found {status} test: {test_name}")

                # Find mismatch images for this test within the current test item
                # Mismatch images are in links with href containing 'mismatch'
                mismatch_images = []

                # Ensure report_url ends with slash for proper urljoin behavior
                base_url_for_images = report_url if report_url.endswith('/') else report_url + '/'

                # Look for mismatch links within this specific test item
                # These are typically in <a> tags with href like "./mismatch/test_name/0.png"
                mismatch_links = item.find_all('a', href=lambda x: x and 'mismatch' in x.lower())

                for link in mismatch_links:
                    href = link.get('href', '')
                    mismatch_url = urljoin(base_url_for_images, href)
                    if mismatch_url not in mismatch_images:
                        mismatch_images.append(mismatch_url)
                        logger.debug(f"Found mismatch image: {mismatch_url}")

                # Log warning if no mismatch images found for a failed test
                if not mismatch_images:
                    logger.warning(f"Test '{test_name}' marked as {status} but has no mismatch images")

                # Extract additional details from test table within this test item
                details = ""
                timestamp = ""

                # Find the test detail table within the current test item
                # Look for table rows with "MatchNotEqual" or similar failure indicators
                detail_table = item.find('table', class_='bordered table-results')
                if detail_table:
                    rows = detail_table.find_all('tr')
                    for row in rows:
                        row_text = row.get_text(strip=True)
                        if 'MatchNotEqual' in row_text or 'Crash' in row_text or 'Fail' in row_text:
                            cells = row.find_all('td')
                            if len(cells) >= 2:
                                timestamp = cells[1].get_text(strip=True)
                            if len(cells) >= 4:
                                details = cells[3].get_text(strip=True)[:500]  # Limit details length

                # Always append test case, even if no mismatch images found
                # This ensures all failed/fatal tests are captured
                failed_tests.append({
                    'test_name': test_name,
                    'status': status,
                    'mismatch_images': mismatch_images,  # May be empty list
                    'timestamp': timestamp,
                    'details': details
                })

            except Exception as e:
                logger.warning(f"Error parsing test item: {e}")
                continue

        logger.info(f"Found {len(failed_tests)} failed/fatal tests in ExtentReport")
        return failed_tests
