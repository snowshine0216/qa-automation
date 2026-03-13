# qm_app/services/scraping/aba_scraper.py
import asyncio
from collections import defaultdict
import time
from typing import List, Tuple, Union
from bs4 import BeautifulSoup
import sys
import os
from pathlib import Path
import django
from django.conf import settings
import traceback
from asgiref.sync import sync_to_async


# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))
from qm_app.services.scraping.models.aba_scraper_model import AbaScraperModel
from qm_app.utils.helper import hash_content

# Initialize Django settings
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
django.setup()

from qm_app.services.scraping.web_scraper import WebScraper
from qm_app.utils.text_utils import sanitize_text
from qm_app.utils.logger import app_logger as logger
from qm_app.utils.similarity_api import SimilarityAPI
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set


def is_meaningful_message(message_text: str) -> bool:
    message_text = message_text.strip()
    return 'Click the cell to see more details' not in message_text and 'The two strings are not equal to each other.' not in message_text


class AbaScraper():
    def __init__(self, debug=False):
        self.base_url = settings.ABA_BASE_URL
        self.similarity_api = SimilarityAPI()
        self.action_set = set()
        self.logs_set = set()
        self.cache_key_prefix = 'aba_scraper_v9'
        self.cache_ttl = 60 * 60 * 24 * 30  # 30 days
        self.safe_cache_get = (sync_to_async)(safe_cache_get)
        self.safe_cache_set = (sync_to_async)(safe_cache_set)
        self._BREAK_CONDITIONS = ['Server is not running', 'Login failed', '503']
        self.debug = debug

    def get_similarity_api(self):
        return self.similarity_api

    async def get_html_content_parse(self, url: str):
        """
        Fetch and parse HTML content with retry logic

        Args:
            url (str): URL to fetch

        Returns:
            BeautifulSoup object or None if failed
        """

        retry_delay = 30  # 30 seconds
        max_retries = 10

        for attempt in range(max_retries):
            try:
                logger.debug(f"Fetching content from {url} (attempt {attempt + 1}/{max_retries})")

                async with WebScraper(concurrency_limit=10) as scraper:
                    html_content = await scraper.fetch_page(url)
                    if html_content == 404:
                        return 404
                    if not html_content:
                        logger.warning(f"Failed to fetch content from {url} on attempt {attempt + 1}")
                        if attempt < max_retries - 1:
                            logger.info(f"Retrying in {retry_delay} seconds...")
                            await asyncio.sleep(retry_delay)
                            continue
                        else:
                            logger.error(f"Failed to fetch content after {max_retries} attempts")
                            return None

                    # Parse the HTML
                    logger.debug(f"Parsing HTML from {url}")
                    soup = await scraper.parse_html(html_content)
                    if not soup:
                        logger.warning(f"Failed to parse HTML from {url} on attempt {attempt + 1}")
                        if attempt < max_retries - 1:
                            logger.info(f"Retrying in {retry_delay} seconds...")
                            await asyncio.sleep(retry_delay)
                            continue
                        else:
                            logger.error(f"Failed to parse HTML after {max_retries} attempts")
                            return None

                    # Success - return the parsed soup
                    logger.info(f"Successfully fetched and parsed {url} on attempt {attempt + 1}")
                    return soup

            except Exception as e:
                logger.error(f"Error fetching/parsing {url} on attempt {attempt + 1}: {str(e)}")
                if attempt < max_retries - 1:
                    logger.info(f"Retrying in {retry_delay} seconds...")
                    await asyncio.sleep(retry_delay)
                    continue
                else:
                    logger.error(f"Failed to fetch/parse after {max_retries} attempts")
                    return None

    async def process_url(self, url: str) -> List[AbaScraperModel]:
        """
        Process a single URL and extract log data

        Args:
            url (str): URL path to scrape (will be combined with base_url)

        Returns:
            List[AbaScraperModel]: List of extracted log entries as AbaScraperModel instances.
            Each instance contains:
                - action: Action type (str)
                - log: Log content (str)
                - scenario: Set of scenario names (Set[str])

            Returns empty list if processing fails or no data found.

        Example return:
            [
                AbaScraperModel(action='CheckXML', log='json detected...', scenario={'AB14_GULwithFlagAIBotConfigs'}),
                AbaScraperModel(action='memory_leak_call_stacks', log='stack trace...', scenario=set()),
                AbaScraperModel(action='assertion_errors', log='error details...', scenario=set())
            ]
        """
        try:
            # Build full URL
            start_time = time.time()
            full_url = self.base_url + url
            if full_url.endswith(':'):
                full_url = full_url[:-1]

            logger.info(f"Processing URL {full_url}")
            cache_key = f"{self.cache_key_prefix}_{hash_content(full_url)}"
            result = safe_cache_get(cache_key)
            if result and not self.debug:
                logger.info(f"Cache hit for {full_url}")
                # Convert cached dictionaries back to AbaScraperModel if needed
                if result and len(result) > 0 and isinstance(result[0], dict):
                    converted_result = [AbaScraperModel(
                        action=item.get('action'),
                        log=item.get('log'),
                        scenario=item.get('scenario', set())
                    ) for item in result]
                    return converted_result
                return result

            # Use the retry-enabled HTML fetching method
            soup = await self.get_html_content_parse(full_url)
            if soup == 404:
                return [AbaScraperModel(action=None, log='404', scenario=set())]
            if not soup:
                logger.error(f"Failed to get HTML from {full_url}")
                return []  # Return empty list instead of None

            # Extract data from the page
            logger.debug(f"Extracting failed tests from {full_url}")
            failed_items = self.get_failed_tests(soup)

            logger.debug(f"Extracting actions and logs from {full_url}")
            results = self.get_actions_and_logs(soup, failed_items)

            # Ensure results is a list
            if not isinstance(results, list):
                results = []

            def filter_logs_if_has_both_summary_and_detailed_logs_by_scenario(results: List[AbaScraperModel]) -> List[AbaScraperModel]:
                """
                Filter logs if has both summary and detailed logs by scenario
                """
                grouped_logs = defaultdict(list)
                updated_results = []
                for log in results:
                    grouped_logs[str(log.scenario)].append(log)
                for logs in grouped_logs.values():
                    if len(logs) > 1 and any((log.action == 'Summary' or log.action == 'CucumberTest') for log in logs):
                        # remove the log with action named 'summary'
                        no_summary_logs = [log for log in logs if (log.action != 'Summary' and log.action != 'CucumberTest') and log.log]
                        if len(no_summary_logs) == 0:
                            summary_logs = [log for log in logs if log.action == 'Summary' or log.action == 'CucumberTest']
                            updated_results.extend(summary_logs)
                        else:
                            # retrieve the distinct logs
                            new_logs = []
                            distinct_logs = []
                            for log in no_summary_logs:
                                if log.log[:25] not in distinct_logs:
                                    distinct_logs.append(log.log[:25])
                                    new_logs.append(log)
                            if len(new_logs) < 5:
                                updated_results.extend(new_logs)
                            else:
                                new_logs = [log for log in logs if log.action == 'Summary' or log.action == 'CucumberTest']
                                updated_results.extend(new_logs)
                    else:
                        updated_results.extend(logs)
                return updated_results
            results = filter_logs_if_has_both_summary_and_detailed_logs_by_scenario(results)

            # Add memory leak information
            memory_leak_call_stacks = self.get_memory_leak_call_stacks(soup, results)
            if memory_leak_call_stacks:  # Only add if there's actual content
                results.append(AbaScraperModel(
                    action='memory_leak_call_stacks',
                    log=memory_leak_call_stacks,
                    scenario=set()
                ))

            # Add assertion errors
            assertion_errors = self.get_sibling_table_under_memory_leak_table(soup, results)
            if assertion_errors:  # Only add if there's actual content
                results.append(AbaScraperModel(
                    action='assertion_errors',
                    log=assertion_errors,
                    scenario=set()
                ))

            # Log completion
            end_time = time.time()
            logger.info(f"Successfully processed {full_url} in {end_time - start_time:.2f} seconds, extracted {len(results)} log entries")

            # Cache successful results (even if empty)
            if results:
                safe_cache_set(cache_key, results, timeout=self.cache_ttl)

            return results

        except Exception as e:
            logger.error(f"Error processing URL {url}: {str(e)}")
            logger.debug(f"Traceback: {traceback.format_exc()}")
            return []  # Return empty list instead of None for consistency

    def get_failed_tests(self, soup: BeautifulSoup):
        """Extract all failed tests."""
        result_div = soup.find('div', id='Result')

        if not result_div:
            return []  # Return an empty list if the 'Result' div is not found

        # Find all h3 elements with the specified class and string within the 'Result' div
        failed_sections = result_div.find_all(
            'h3', class_='controlPanelOptionSubPanelTitle', string=' Fail '
        )
        failed_items = []
        failed_items_set = set()
        for section in failed_sections:
            items = section.find_all_next(
                'p', class_='controlPanelOptionSubPanelItemFail')
            for item in items:
                # # Ensure we stop if we hit another <h3>, as we only want items under the 'Fail' section
                # if item.find_previous('h3').get_text(strip=True) != 'Fail':
                #     break
                item_id = item.get('id')
                item_text = item.get_text().strip()
                if item_id not in failed_items_set:
                    failed_items_set.add(item_id)
                    logger.debug(f'Failed test ID: {item_id}, Text: {item_text}')
                    failed_items.append({'id': item_id, 'name': item_text})
        return failed_items

    def get_actions_and_logs(self, soup: BeautifulSoup, failed_items: list) -> List[AbaScraperModel]:
        """Extract actions and logs from failed tests.
        Return:
            List[AbaScraperModel]: List of AbaScraperModel instances
        """
        results = []
        for idx, item in enumerate(failed_items):
            logger.debug(f"Processing failed item - ID: {item['id']}, Text: {item['name']}")
            test_section_id = f"test{item['id']}"
            test_section = soup.find('div', id=test_section_id)  # detail[item['name']] = []
            should_break = False  # Flag to control outer loop breaking
            should_break_inner = False  # Flag to control inner loop breaking

            if test_section:
                failed_sections = test_section.find_all('tr', class_='errorParentRow')
                for failed_section in failed_sections:
                    failed_texts = failed_section.find_all('td', class_='detailTableContentFail')
                    # Extract action from failed texts
                    action = None
                    type = None
                    logs = None
                    if len(failed_texts) > 1:
                        action = failed_texts[1].get_text().strip()
                    messages = failed_section.find_all('p', class_='caseMessageFail')

                    if messages:  # top priority is to extract failed message
                        meaningful_messages = []
                        for message in messages:
                            text = message.get_text().strip()
                            if is_meaningful_message(text):
                                meaningful_messages.append(sanitize_text(text))
                        logs = '\n'.join(meaningful_messages)
                    else:  # if no failed message then extract the whole raw content
                        logs = self.extract_message_from_failed_section(failed_section, action)
                    if action in ['Summary'] and messages:
                        should_break_inner = True  # if summary or cucumber test with failed message, then don't extract the rest failed sections
                    elif action == 'Summary' and not messages:
                        continue  # skip summary with no messages, continue to the next failed section
                    # elif action == 'Exception' and messages:
                    #     continue  # skip exception with messages, continue to the next failed section
                    elif action == 'CucumberTest' and not messages:
                        continue  # skip cucumber test with no messages, continue to the next failed section

                    # for logs , we need to extract the logs from the sibling table if any
                    logs_from_sibling_table = self.extract_failed_message_from_sibling_table(failed_section)
                    if logs_from_sibling_table:
                        if logs:
                            logs += '.\n' + logs_from_sibling_table
                        else:
                            logs = logs_from_sibling_table
                        type = 'case_table'

                    # Only process if we have valid logs
                    self.review_and_add_if_not_match(new_log=logs, action=action, scenario=item['name'], results=results, type=type)

                    # Check for break conditions

                    if any(logs and cond.lower() in logs.lower() for cond in self._BREAK_CONDITIONS):
                        # should append all the other items in the same section to the result
                        result_to_update = AbaScraperModel.find_matching(results, action, logs)
                        if result_to_update:
                            remaining_scenarios = {name.get('name') for name in failed_items[idx + 1:]}
                            result_to_update.add_scenarios(remaining_scenarios)
                        else:
                            all_scenarios = {name.get('name') for name in failed_items[idx:]}
                            new_model = AbaScraperModel(action=action, log=logs)
                            new_model.add_scenarios(all_scenarios)
                            results.append(new_model)
                        should_break = True
                        should_break_inner = True

                    if should_break_inner:  # for any case, we only break inner loop
                        break

            # Break out of the outer loop if break conditions were met
            if should_break:
                break

        return results

    def extract_failed_message_from_case_table(self, case_table) -> Union[str, None]:
        """Extract failed message from case table, specifically from <pre> tags in detailTableContentPass cells."""
        extracted_texts = []

        # Extract from regular messages
        messages = case_table.find_all('p')
        if messages:
            extracted_texts.extend([sanitize_text(message.get_text().strip()) for message in messages])

        # Extract text with font color="#cc0000" from <pre> tags in detailTableContentPass cells
        pass_cells = case_table.find_all('td', class_='detailTableContentPass')
        normal_texts = []
        for cell in pass_cells:
            pre_tags = cell.find_all('pre')
            for pre_tag in pre_tags:
                red_font_text = self.extract_font_color_text(pre_tag)
                normal_text = pre_tag.get_text().strip()
                if red_font_text:
                    extracted_texts.append(red_font_text)
                if normal_text:
                    normal_texts.append(normal_text)

        filtered_extracted_texts = list(filter(lambda x: x and x.strip(), extracted_texts))
        filtered_normal_texts = list(filter(lambda x: x and x.strip(), normal_texts))

        if filtered_extracted_texts:
            return '\n'.join(filtered_extracted_texts)
        else:
            return '\n'.join(filtered_normal_texts)

    def extract_message_from_failed_section(self, failed_section, action: str) -> Union[str, None]:
        """Extract message from failed section."""
        messages = failed_section.find_all('p')
        logs = None

        def _filter_list_by_action() -> List[str]:
            if action.find('GenerateRequestFromJson') != -1:
                return ['{"caches":']
            else:
                return [
                    'Script path:',
                    'Output redirected to:',
                    'Script command line argument:',
                    'Remote Username:',
                    'Remote key file:',
                    'Script is copied to',
                    'Script execution completed',
                    'Outputs of the Python script:',
                    'EResourceWarning:',
                    '=' * 10,  # Simplified pattern match
                    '-' * 10,  # Simplified pattern match
                    'Fail',
                    'MatchNot',
                ]

        to_filter = _filter_list_by_action()

        # Extract logs from messages
        logs_list = []
        for message in messages:
            text = message.get_text().strip()
            # Filter out common unwanted texts
            if not any(substring in text for substring in to_filter):
                logs_list.append(sanitize_text(text))

        # if logs_list is empty, then extract the whole raw content
        if logs_list:
            logs = ''.join(logs_list)
        return logs

        # Check for sibling table with class="caseTable"
        # Search in next siblings for caseTable

    def extract_failed_message_from_sibling_table(self, failed_section) -> Union[str, None]:
        """Extract failed message from case table."""
        current_element = failed_section

        sibling = current_element.find_next_sibling()
        if not sibling:
            return None

        def extract_failed_message_from_sibling_table_helper(sibling) -> Union[str, None]:
            # Check if sibling contains a caseTable
            logs_list = []
            case_table = sibling.find('table', class_='caseTable')
            if case_table:
                case_table_message = self.extract_failed_message_from_case_table(case_table)
                if case_table_message:
                    logs_list.append(case_table_message)
                else:
                    error_compare_cell_message = self.extract_texts_from_error_compare_cell(case_table)
                    if error_compare_cell_message:
                        logs_list.append(error_compare_cell_message)

            logs = ''.join(logs_list)
            return logs

        # add local helper function to extract failed message from checkServerJson
        def extract_failed_message_from_check_server_json(sibling) -> Union[str, None]:
            logs_list = []
            diff_table = sibling.find('table', class_='diff')
            if diff_table:
                diff_table_message = diff_table.find_all('span', class_='diff_sub')
                if diff_table_message:
                    for msg in diff_table_message:
                        logs_list.append(sanitize_text(msg.get_text().strip()))
            return '\n'.join(logs_list)

        logs = extract_failed_message_from_sibling_table_helper(sibling)
        if not logs:
            logs = extract_failed_message_from_check_server_json(sibling)
        return logs

    def extract_texts_from_error_compare_cell(self, case_table) -> Union[str, None]:
        """Extract texts from error compare cell."""
        # get 2nd td tag
        error_compare_cell = case_table.find_all('td', class_='errorCompareCell')
        selected_cell = None
        if len(error_compare_cell) > 1:
            selected_cell = error_compare_cell[1]
        elif len(error_compare_cell) == 1:
            selected_cell = error_compare_cell[0]
        if selected_cell:
            textarea = selected_cell.find('textarea', class_='comparisonTextarea')
            if textarea:
                # Try multiple methods to extract text content
                text_content = textarea.get_text(strip=True)
                if not text_content:
                    text_content = textarea.text.strip() if textarea.text else None
                if not text_content:
                    # Try to get the string content directly
                    text_content = textarea.string.strip() if textarea.string else None
                if not text_content and textarea.contents:
                    # Get all text content from contents
                    text_content = ''.join(str(content).strip() for content in textarea.contents if content).strip()
                return text_content if text_content else None
        return None

    def extract_font_color_text(self, element) -> Union[str, None]:
        """Extract text from font elements with specific color."""
        # need to check if the element content contains $failStart
        # if so , extract text in ---$failStart$cognitiveSearchFlags=null$failEnd$---  and return the text: cognitiveSearchFlags=null
        if '$failStart' in element.get_text():
            fail_start = element.get_text().find('$failStart')
            fail_end = element.get_text().find('$failEnd')
            if fail_start != -1 and fail_end != -1:
                return element.get_text()[fail_start + len('$failStart') + 1:fail_end]  # remove the $
        return None

    def get_memory_leak_call_stacks(self, soup, results: list):
        """Extract memory leak call stacks from the page.
        """
        stacks = set()
        table = soup.find('table', class_='memoryLeakTable')
        if not table:
            return None
        rows = table.find_all('td', class_='detailTableContentPass')
        if len(rows) == 0:
            rows = table.find_all('td', class_='detailTableContentFail')
        if len(rows) == 1:
            stacks = rows[0].get_text().strip()
            if 'There were no leaks found' not in stacks:
                return stacks
            return None
        for row in rows[:3]:
            ul = row.find('ul')
            if ul:
                for li in ul.find_all('li'):
                    stack = li.get_text().strip()
                    if '\\jenkins' not in stack:
                        sanitized_stack = sanitize_text(stack)
                        if sanitized_stack not in stacks:
                            stacks.add(sanitized_stack)
        stacks = '\n'.join(stacks)
        return stacks

    def get_sibling_table_under_memory_leak_table(self, soup, results: list = []):
        """Extract sibling table under memory leak table.
        """
        table = soup.find('table', class_='memoryLeakTable')
        if not table:
            return None
        next_table = table.find_next('table')
        if not next_table:
            return None
        logs = set()
        rows = next_table.find_all('td')
        for row in rows[:15]:
            sanitized_log = sanitize_text(row.get_text().strip())
            if sanitized_log not in logs:
                logs.add(sanitized_log)
        return '\n'.join(logs)

    def update_result(self, results: list, result: Union[AbaScraperModel, None], action: str, log: Union[str, None], scenario: str, type: str):
        """Update or create a result using AbaScraperModel."""
        if not result:
            new_model = AbaScraperModel.create_with_scenario(action, log, scenario, type)
            results.append(new_model)
            return new_model
        else:
            if scenario:
                result.add_scenario(scenario)
            return result

    def find_result(self, results: list, action: str, log: Union[str, None]) -> Union[AbaScraperModel, None]:
        """Find a matching result using AbaScraperModel."""
        return AbaScraperModel.find_matching(results, action, log)

    def review_and_add_if_not_match(self, new_log: Union[str, None], action: str, results: list, scenario: str, type: str):
        """
        Compare new_log to each log in logs_set using the similarity API.
        If no log in logs_set is similar enough, add new_log to logs_set.
        Returns True if added, False if matched.
        """
        if not new_log and action:
            if action not in self.action_set:
                self.action_set.add(action)
                self.update_result(results=results, result=None, action=action, log=new_log, scenario=scenario, type=type)
                return
            else:
                result_to_update = self.find_result(results, action, new_log)
                if result_to_update and scenario:
                    result_to_update.add_scenario(scenario)
                else:
                    self.update_result(results=results, result=result_to_update, action=action, log=new_log, scenario=scenario, type=type)
                return
        if action:
            self.action_set.add(action)
        if new_log in self.logs_set:
            result_to_update = self.find_result(results, action, new_log)
            if result_to_update and scenario:
                result_to_update.add_scenario(scenario)
            else:
                self.update_result(results=results, result=result_to_update, action=action, log=new_log, scenario=scenario, type=type)
            return

        # No match found, add to set
        self.logs_set.add(new_log)
        self.update_result(results=results, result=None, action=action, log=new_log, scenario=scenario, type=type)
        # return results

    async def crawl_log_by_link(self, link: str) -> Tuple[str, List[AbaScraperModel]]:
        """
        Process web content for a test result

        Args:
            link: URL to process

        Returns:
            Tuple[str, List[AbaScraperModel]]: Parsed log data or empty list if failed
        """
        cache_key = f"{self.cache_key_prefix}_{hash_content(link)}"
        cached = await self.safe_cache_get(cache_key)
        if cached is not None and not self.debug:
            # Convert cached dictionaries back to AbaScraperModel if needed
            if cached and len(cached) > 0 and isinstance(cached[0], dict):
                converted_cached = [AbaScraperModel(
                    action=item.get('action'),
                    log=item.get('log'),
                    scenario=item.get('scenario', set())
                ) for item in cached]
                return link, converted_cached
            return link, cached

        try:
            detail = await self.process_url(link)
            if detail and detail[0].log != '404':
                await self.safe_cache_set(cache_key, detail, timeout=self.cache_ttl)
                return link, detail  # Return parsed data, not raw detail
        except Exception as e:
            logger.error(f"Error processing URL {link}: {str(e)}")

        logger.warning(f"Get Empty log content from {link}")
        return link, []  # Return empty list instead of None


async def main():
    scraper = AbaScraper(debug=True)
    url = '11.5.1000.0042/Regression/T896/Linux/output.html'
    # 11.5.0800.0106/Acceptance/T69/Linux/output.html cucumber test
    # 11.5.0800.0118/Acceptance/T1096/Linux/output.html -> cucumber test should only retain summary log
    # 11.5.0700.0133/Regression/T1054/Win64/output.html -> remove exception if there is already log in the result
    # 11.5.0800.0061/Acceptance/T1015/Linux/output.html -> check server json
    # 11.5.0700.0074/Regression_Cluster/T631/Linux/output.html -> check xml
    # 11.5.0700.0020/Acceptance/T959/Linux/output.html have case table
    # '11.5.0600.0124/Regression/T53/MCI/output.html'
    # '11.5.0600.0090/Regression/T966/Win64/output.html'
    # summary has: 11.5.0600.0082/Acceptance/T731/MCI/output.html
    # url = '11.5.0500.0050/Regression/T1100/Win64/output.html' -> cucumber login failed
    # url = '11.5.0500.0028/Regression/T58/Linux/output.html'
    detail = await scraper.process_url(url)
    print(detail)

if __name__ == "__main__":
    asyncio.run(main())
