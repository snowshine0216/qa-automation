import asyncio
import json
import re

import sys
from pathlib import Path
import traceback
from typing import Any, List, Optional, Set, Tuple, Union
from asgiref.sync import sync_to_async
from chromadb.api.types import QueryResult


# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
from qm_app.services.aba_v2.aba_models.statistics import Statistics
from qm_app.services.aba_v2.ana_prepare.note_process import NoteProcess
from qm_app.services.chroma.chroma_service import ChromaService
from qm_app.services.scraping.aba_scraper import AbaScraper
from qm_app.services.scraping.models.aba_scraper_model import AbaScraperModel
from qm_app.services.aba_v2.ana_prepare.models.chroma_model import ChromaMetadataModel
from qm_app.services.aba_v2.ana_prepare.models.test_result_model import TestResultModel
from qm_app.utils.logger import app_logger as logger
from qm_app.models.aba_models import ABATestResult
from qm_app.utils.helper import hash_content
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set

from qm_app.services.db_service.db_operation import get_last_failed_history_data, get_last_failed_history_data_with_distinct_build_numbers, get_single_log_data, save_log_data_to_db, update_save_to_log


DISTANCE_THRESHOLD = 0.1


class ChromaProcess():
    def __init__(self, cache_ttl=60 * 60 * 24, cache_key_prefix='chroma_process_v5', debug=False):
        self.chroma_service = ChromaService()
        self.aba_scraper = AbaScraper(debug=debug)
        self.similarity_api = self.aba_scraper.get_similarity_api()
        self.note_process = NoteProcess()
        self.cache_ttl = cache_ttl
        self.cache_key_prefix = cache_key_prefix
        self.safe_cache_get = sync_to_async(safe_cache_get)
        self.safe_cache_set = sync_to_async(safe_cache_set)
        self.debug = debug

    async def _metadata_filter_by_test_name(self, test_name: str) -> dict:
        """
        Filter metadata by test name
        """
        return {
            'test_name': {'$eq': test_name}
        }

    async def get_last_failed_history_data_with_log_data(self, test_name: str, level_id: int, scenario_groupname: Optional[str] = None, limit: int = 1) -> List[Tuple[ABATestResult, List[AbaScraperModel]]]:
        last_failed_history_data = await get_last_failed_history_data(test_name, level_id, scenario_groupname, limit)
        result_links = [result.result_link for result in last_failed_history_data]
        task = [self.get_log_data_by_link(str(result_link)) for result_link in result_links]
        log_data = await asyncio.gather(*task)
        return list(zip(last_failed_history_data, log_data))

    async def _metadata_filter_by_build_number(self, *build_numbers: str) -> dict:
        """
        Filter metadata by test result links.

        Args:
            *links (str): One or more test result links to filter by.
                Example: 'https://aba.apple.com/test-result/123'

        Returns:
            dict: A MongoDB query filter for test result links.
                Example:
                {
                    'test_result_link': {
                        "$in": [
                            'https://aba.apple.com/test-result/123',
                            'https://aba.apple.com/test-result/456'
                        ]
                    }
                }

        Raises:
            ValueError: If no links are provided or if any link is not a string.
        """
        if not build_numbers:
            raise ValueError("At least one test result link must be provided")

        if not all(isinstance(build_number, str) for build_number in build_numbers):
            raise ValueError("All links must be strings")

        return {
            'build_number': {"$in": list(build_numbers)}
        }

    async def get_log_data_by_link(self, link: str) -> List[AbaScraperModel]:
        cache_key = f"{self.cache_key_prefix}_{hash_content(link)}"
        cached = await self.safe_cache_get(cache_key)
        if cached is not None and not self.debug:
            # Convert cached dictionaries back to AbaScraperModel if needed
            if cached and isinstance(cached[0], dict):
                return [AbaScraperModel(
                    action=item.get('action'),
                    log=item.get('log'),
                    scenario=item.get('scenario', set())
                ) for item in cached]
            return cached
        log_data = await get_single_log_data(link, debug=self.debug)
        parsed_log = log_data.get('log_data', [])
        if not parsed_log:
            _, parsed_log = await self.aba_scraper.crawl_log_by_link(link)
            if parsed_log:
                # Convert to dictionaries for database storage
                parsed_log_dicts = [model.to_dict() for model in parsed_log]
                await save_log_data_to_db([(link, parsed_log_dicts)])
                await update_save_to_log([link], save_value=1)
                await self.safe_cache_set(cache_key, parsed_log_dicts, timeout=self.cache_ttl)
        else:
            # Convert database dictionaries to AbaScraperModel
            parsed_log = [AbaScraperModel(
                action=item.get('action'),
                log=item.get('log'),
                scenario=item.get('scenario', set())
            ) for item in parsed_log]
            # we should also save the log to cache
            await self.safe_cache_set(cache_key, parsed_log, timeout=self.cache_ttl)
        return parsed_log

    async def _metadata_filter_by_and(self, *conditions: dict) -> dict:
        """
        Combine multiple metadata filters using AND logic.

        Args:
            *conditions (dict): One or more MongoDB query conditions to combine.
                Each condition should be a valid MongoDB query filter.
                Example conditions:
                {
                    'test_name': {'$eq': 'test_name'}
                }
                {
                    'test_result_link': {
                        "$in": [
                            'https://aba.apple.com/test-result/123',
                            'https://aba.apple.com/test-result/456'
                        ]
                    }
                }

        Returns:
            dict: A combined MongoDB query filter using AND logic.
                Example:
                {
                    "$and": [
                        {
                            'test_name': {'$eq': 'test_name'}
                        },
                        {
                            'test_result_link': {
                                "$in": [
                                    'https://aba.apple.com/test-result/123',
                                    'https://aba.apple.com/test-result/456'
                                ]
                            }
                        }
                    ]
                }

        Raises:
            ValueError: If no conditions are provided or if any condition is not a dictionary.
        """
        if not conditions:
            raise ValueError("At least one condition must be provided")

        if not all(isinstance(condition, dict) for condition in conditions):
            raise ValueError("All conditions must be dictionaries")

        return {
            "$and": list(conditions)
        }

    async def _filter_chroma_result(self, chroma_result: QueryResult, scenario: Optional[Set[str]], action: str) -> Optional[dict]:
        """
        Filter chroma result
        if the input scenario is not None, we will filter the result by scenario firstly.
        if not found the matched scenario, we will return the first result with note id.

        Args:
            chroma_result (dict): The result from ChromaDB search
            scenario (list): The scenario to filter by
            action (str): The action to filter by
        Returns:
            dict: Filtered result with id, metadata and match_type
                Example:
                {
                    'id': 'doc_id',
                    'metadata': {...},
                    'match_type': 'exact' or 'similar'
                }
        """
        result = {}
        having_note_idx = []
        actions_in_chroma = {}
        scenarios_in_chroma = {}
        action_match_idx = []

        if not chroma_result or not chroma_result.get('ids') or not chroma_result['ids'][0]:
            return result

        logger.info(f"Found {len(chroma_result['ids'][0])} similarity results")

        for idx, metadata in enumerate(chroma_result.get('metadatas', [[]])[0]):  # type: ignore
            if not metadata:
                continue

            # Check if the result has note information
            has_note = bool(metadata.get('note_id') or metadata.get('concatenated_notes'))
            if not has_note:
                continue

            having_note_idx.append(idx)
            actions_in_chroma[idx] = metadata.get('action', '')
            # Parse scenario from JSON string if it's stored as JSON
            # load scenario from json string
            try:
                scenarios_in_chroma[idx] = json.loads(metadata.get('scenario', ''))  # type: ignore
            except (json.JSONDecodeError, AttributeError):
                scenarios_in_chroma[idx] = metadata.get('scenario', '')

        async def _extract_chroma_result_by_distance(chroma_result: QueryResult, idx: int) -> Optional[float]:
            """
            Filter chroma result by distance
            """
            distance = chroma_result['distances'][0][idx] if chroma_result['distances'] else 1
            if isinstance(distance, list) or isinstance(distance, tuple):
                distance = distance[0]
            return round(distance, 2)

        async def _check_action_match() -> None:
            """
            Check if the action is match
            should update the action_match_idx list with matched indices
            """
            for idx, action_to_check in actions_in_chroma.items():
                if action == action_to_check:
                    action_match_idx.append(idx)

        async def _check_scenario_match() -> Tuple[Optional[int], Optional[str]]:
            """
            Priority logic:
            1. If actions match and all scenarios match -> return idx and 'exact'
            2. If actions match but not all scenarios match -> return scenario partial match
            3. If only actions match -> return action match idx
            4. If no action match, all scenarios match -> return matched idx and 'similar'
            5. If no action match, partial scenarios match -> return matched scenario idx[0] and 'similar'
            6. None
            """
            async def _helper(idx: int):
                """
                Check scenario matching for a given idx
                Returns (idx, match_type) if scenarios match, otherwise (None, None)
                """
                stored_scenario = scenarios_in_chroma[idx]
                if isinstance(stored_scenario, list):
                    stored_scenario_set = set(stored_scenario)
                elif isinstance(stored_scenario, str):
                    stored_scenario_set = {stored_scenario}
                else:
                    stored_scenario_set = set()

                # Convert input scenario to set for comparison
                input_scenario_set = set(scenario) if isinstance(scenario, (list, set)) else {scenario}

                # Count exact matches
                scenario_matched_cnt = len(input_scenario_set.intersection(stored_scenario_set))

                if scenario_matched_cnt == len(input_scenario_set):
                    return 'exact'
                elif scenario_matched_cnt > 0:
                    return 'partial'
                return None

            # Collect scenario matches for later use
            action_with_exact_scenario = []
            action_with_partial_scenario = []
            no_action_exact_scenario = []
            no_action_partial_scenario = []

            # Case 1-3: Actions match
            if action_match_idx:
                for idx in action_match_idx:
                    if idx in scenarios_in_chroma:
                        match_type = await _helper(idx)
                        if match_type == 'exact':
                            action_with_exact_scenario.append(idx)
                        elif match_type == 'partial':
                            action_with_partial_scenario.append(idx)

                # Case 1: Actions match and all scenarios match
                if action_with_exact_scenario:
                    return action_with_exact_scenario[0], 'exact'

                # Case 2: Actions match but not all scenarios match
                if action_with_partial_scenario:
                    return action_with_partial_scenario[0], 'similar'

                # Case 3: Only actions match (no scenario matches)
                return action_match_idx[0], 'similar'

            # Case 4-5: No action match
            else:
                for idx in scenarios_in_chroma:
                    match_type = await _helper(idx)
                    if match_type == 'exact':
                        no_action_exact_scenario.append(idx)
                    elif match_type == 'partial':
                        no_action_partial_scenario.append(idx)

                # Case 4: No action match, all scenarios match
                if no_action_exact_scenario:
                    return no_action_exact_scenario[0], 'similar'

                # Case 5: No action match, partial scenarios match
                if no_action_partial_scenario:
                    return no_action_partial_scenario[0], 'similar'

            # Case 6: None
            return None, None

        await _check_action_match()
        matched_idx, match_type = await _check_scenario_match()

        async def _filter_chroma_result_by_distance(chroma_result: QueryResult, idx: int) -> Optional[dict]:
            """
            Filter chroma result by distance
            """
            distance = await _extract_chroma_result_by_distance(chroma_result, idx)
            if distance is not None and distance < DISTANCE_THRESHOLD:
                logger.info(f"Found {match_type} match for scenario: {scenario} and action: {action} with distance_threshold: {DISTANCE_THRESHOLD}")
                return {
                    'id': chroma_result['ids'][0][idx] if chroma_result['ids'] else '',
                    'metadata': chroma_result['metadatas'][0][idx] if chroma_result['metadatas'] else {},
                    'match_type': match_type,
                    'chroma_log': chroma_result['documents'][0][idx] if chroma_result['documents'] else '',
                    'distance': distance
                }
            logger.info(f"No match found for scenario: {scenario} and action: {action}")
            return result

        if matched_idx is not None:
            # logger.info(f"Found {match_type} match for scenario:  {scenario} and action: {action}, continue to filter by distance")
            filtered_chroma_result = await _filter_chroma_result_by_distance(chroma_result, matched_idx)
            if filtered_chroma_result:
                return filtered_chroma_result

        # if no action match, check if scenario is similar match
        elif having_note_idx:
            match_type = 'similar'
            # logger.info("No exact scenario match found, continue to filter by distance")
            filtered_chroma_result = await _filter_chroma_result_by_distance(chroma_result, having_note_idx[0])
            if filtered_chroma_result:
                return filtered_chroma_result
            else:
                return result
        else:
            logger.info("No match found")
            return result

    async def search_chroma_db(self, log_data: AbaScraperModel, metadata_filter: Optional[dict] = None, scenario: Optional[str] = None) -> Optional[dict]:
        """
        Search ChromaDB for matching log content
        """
        def _need_exact_match(type: str, log_content: str, action: str) -> bool:
            """
            Check if the log data need exact match
            """
            type_lower = type.lower() if type else ''
            log_content_lower = log_content.lower() if log_content else ''
            action_lower = action.lower() if action else ''
            if log_content_lower and type_lower == 'case_table':
                return True
            if 'checkserverjson' in action_lower:
                return True
            if 'matchregexinlogs' in action_lower:
                return True
            if 'targetpdf number of pages not equals baselinepdf' in log_content_lower:
                return True
            if 'the jsonstringvariablename does not macth the reglar expression.' in log_content_lower:
                return True
            if 'executepython' in action_lower:
                return True
            return False
        try:
            logger.info(f"Performing similarity search in ChromaDB for test: {metadata_filter}")
            log_content = log_data.log or ''
            action = log_data.action or ''
            type = log_data.type or ''  # need to special handle case_table type
            document_filter = None
            if _need_exact_match(type, log_content, action):
                document_filter = {
                    "$contains": log_content
                }
            elif type == 'case_table' and not log_content:
                return None  # should skip directly

            # Convert log_content to string if it's not already
            if isinstance(log_content, dict):
                log_content_str = json.dumps(log_content)
            elif log_content is None:
                logger.warning(f"No log content input for {metadata_filter}, skip search chroma db")
                return {}
            else:
                log_content_str = str(log_content)

            cache_key = f"{self.cache_key_prefix}_{hash_content(json.dumps(metadata_filter))}_{hash_content(log_content_str)}"
            cached = await self.safe_cache_get(cache_key)
            if cached is not None and not self.debug:
                return cached
            scenario = log_data.scenario
            similarity_results = await sync_to_async(self.chroma_service.search_documents)(
                log_content_str,
                limit=5,
                metadata_filter=metadata_filter,
                document_filter=document_filter
            )
            result = await self._filter_chroma_result(similarity_results, scenario, action)

            if result:
                await self.safe_cache_set(cache_key, result, timeout=self.cache_ttl)
                logger.info(f"Found {result['match_type']} match for metadata_filter {metadata_filter} and document_filter {document_filter} with id {result['id']}")
            else:
                logger.warning(f"No match found for metadata_filter {metadata_filter} and document_filter {document_filter}")
            return result
        except Exception as e:
            logger.error(f"Error searching ChromaDB for metadata_filter {metadata_filter}: {str(e)}")
            logger.debug(traceback.format_exc())
            return None

    async def _compare_actions_fn(self, current_log: AbaScraperModel, history_log: AbaScraperModel) -> Union[str, bool]:
        """
        Compare current action with history action
        """
        current_action = current_log.action or ''
        history_action = history_log.action or ''
        current_scenario = current_log.scenario
        history_scenario = history_log.scenario
        if not current_action.strip() or not history_action.strip():
            return False
        for cur_scenario in current_scenario:
            for his_scenario in history_scenario:
                if (current_action == history_action) and (cur_scenario == his_scenario):
                    return 'PASS'
        return 'FAIL'

    def create_metadata_model(self, test_result: 'ABATestResult', log_item: 'AbaScraperModel', test_result_id: Optional[int] = None) -> ChromaMetadataModel:
        """
        Create a ChromaMetadataModel instance from test result and log item

        Args:
            test_result: ABATestResult instance
            log_item: AbaScraperModel instance
            test_result_id: Optional test result ID override

        Returns:
            ChromaMetadataModel: Configured metadata model
        """
        return ChromaMetadataModel.from_test_result_and_log_item(
            test_result=test_result,
            log_item=log_item,
            test_result_id=test_result_id
        )

    def store_documents(self, documents):
        """
        Store multiple documents in ChromaDB in a batch

        Args:
            documents: List of tuples (doc_id, content, metadata)
        """
        # Filter out None documents
        valid_documents = [doc for doc in documents if doc is not None]

        if not valid_documents:
            logger.info("No valid documents to store")
            return None

        # Bulk insert is more efficient if supported by ChromaDB
        ids = []
        contents = []
        metadatas = []

        for doc_id, content, metadata in valid_documents:
            ids.append(str(doc_id))  # Ensure IDs are strings
            if isinstance(content, dict):
                content = json.dumps(content)
            contents.append(content)
            # if there is none value  raise error
            if any(value is None for value in metadata.values()):
                # special handle here to filter out the none values in metadata:
                logger.warning(f"None value found in metadata for doc_id: {doc_id} metadata: {metadata}")
                metadata = {key: value for key, value in metadata.items() if value is not None}
            metadatas.append(metadata)

        if ids:
            return self.chroma_service.store_document(
                ids=ids,
                documents=contents,
                metadatas=metadatas
            )
        return None

    async def _construct_documents_for_store(self, test_result: ABATestResult) -> Tuple[int, List[Tuple[str, str, dict]]]:
        """
        Construct documents for store
        """
        test_result_id = test_result.test_result_id

        if not hasattr(test_result, 'concatenated_notes') or not test_result.concatenated_notes:
            logger.warning(f"concatenated_notes is missing for test_result_id {test_result_id}")
            return test_result_id, []  # type: ignore

        log = await self.get_log_data_by_link(str(test_result.result_link))
        if not log or log[0].log == '404':
            logger.warning(f"No log data retrieved for test_result_id {test_result_id}")
            return test_result_id, []  # type: ignore

        # parsed_log = await self._parse_raw_log_data(log)
        result = []
        if log:
            for idx, item in enumerate(log):
                # Create unique ID by appending index to test_result_id
                unique_id = f"{test_result_id}_{idx}"
                content = item.log

                # Skip empty content
                if not content or not content.strip():
                    continue

                # Create metadata using ChromaMetadataModel
                metadata_model = self.create_metadata_model(
                    test_result=test_result,
                    log_item=item,
                    test_result_id=test_result_id  # type: ignore
                )
                metadata = metadata_model.to_dict()

                result.append((unique_id, content, metadata))
        return test_result_id, result  # type: ignore

    async def save_log_to_chroma(self, test_results: List[ABATestResult]) -> Statistics:
        """
        Save logs from test results to ChromaDB

        Args:
            test_results: List of test results to process

        Returns:
            dict: {
                'success_ids': List[str],  # test_result_ids that were successfully saved
                'failed_ids': List[str],   # test_result_ids that failed to save
                'total_documents': int     # total documents attempted to store
            }
        """
        if not test_results:
            return Statistics(failed_count=0, error_message=[], failed_items=[])

        try:
            tasks = [self._construct_documents_for_store(result) for result in test_results]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Process results and categorize success/failure
            valid_results = []
            valid_test_result_ids = []
            failed_test_result_ids = []
            total_documents = 0

            for i, result in enumerate(results):
                test_result_id = test_results[i].test_result_id

                if isinstance(result, Exception):
                    logger.error(f"Error constructing documents for test_result_id {test_result_id}: {result}")
                    failed_test_result_ids.append(test_result_id)
                    continue
                elif result:  # result is a tuple (test_result_id, documents_list)
                    valid_results.extend(result[1])  # type: ignore
                    valid_test_result_ids.append(result[0])  # type: ignore
                    total_documents += len(result[1])  # type: ignore
                else:
                    # Empty result - still consider as processed but no documents
                    logger.warning(f"No documents constructed for test_result_id {test_result_id}")
                    failed_test_result_ids.append(test_result_id)
                    continue

            logger.info(f"Constructed {len(valid_results)} documents for store from {len(test_results)} test results")

            if valid_results:
                try:
                    store_result = self.store_documents(valid_results)
                    if store_result is not None:
                        logger.info(f"Successfully stored {len(valid_results)} documents to ChromaDB")
                        return Statistics(created_count=len(valid_results), failed_count=len(failed_test_result_ids), failed_items=failed_test_result_ids)
                    else:
                        logger.warning("Failed to store documents to ChromaDB")
                        # All valid test results become failed since storage failed
                        failed_test_result_ids.extend(valid_test_result_ids)
                        return Statistics(failed_count=len(valid_test_result_ids), failed_items=failed_test_result_ids)

                except Exception as e:
                    logger.error(f"Error storing documents to ChromaDB: {str(e)}")
                    # All valid test results become failed since storage failed
                    failed_test_result_ids.extend(valid_test_result_ids)
                    return Statistics(failed_count=len(valid_test_result_ids), error_message=[str(e)], failed_items=failed_test_result_ids)
            else:
                logger.warning("No valid documents to store in ChromaDB")
                return Statistics(failed_count=len(valid_test_result_ids), failed_items=[str(id) for id in failed_test_result_ids])

        except Exception as e:
            logger.error(f"Unexpected error in save_log_to_chroma: {str(e)}")
            # All test results failed due to unexpected error
            all_test_result_ids = [str(result.test_result_id) for result in test_results]
            return Statistics(failed_count=len(all_test_result_ids), error_message=[str(e)], failed_items=all_test_result_ids)

    @sync_to_async
    def _check_log_data_no_need_analysis(self, log: AbaScraperModel, filter_enabled: bool = True) -> bool:
        """
        Check if log data is no need to analysis
        """
        action = log.action or None
        log_content = log.log or None
        if ((action and action != '') and (log_content is None or log_content == '')):
            return True
        action_lower = action.lower() if action else ''
        if filter_enabled:
            if action_lower in ['memory_leak_call_stacks', 'compareloglinebyline']:
                return True
        # # if match MatchRegexInLogsA, MatchRegexInLogsB.... return True
        # if re.search(r'matchregexinlogs[a-z]', action_lower):
        #     return True
        # if the log relates to image compare, return True
        # match pattern like: BASELINE: ......AssertionError
        if log_content:
            # if 'BASELINE' in log_content and 'AssertionError' in log_content:
            #     return True
            log_content_lower = log_content.lower() if log_content else ''
            if 'baseline' in log_content_lower and 'assertionerror' in log_content_lower:
                return True
            if 'screenshot failed' in log_content_lower or ' image comparison' in log_content_lower:
                return True
            # if '.png' in log_content_lower and ('[mismatch]' in log_content_lower or 'graph size' in log_content_lower):
            if '.png' in log_content_lower:
                return True
            if 'the output does not match the baseline. please check below files' in log_content_lower:
                return True
            if 'the test might not have been run.' in log_content_lower:
                return True
            # if 'targetpdf number of pages not equals baselinepdf' in log_content_lower:
            #     return True
            # if 'the jsonstringvariablename does not macth the reglar expression.' in log_content_lower:
            #     return True

        # Check for PDF generation with baseline length comparison pattern
        # Matches patterns like: file ".\output\203.erroronly.pdf" generated successfully.baseline length '5815'. length of the export data generated '6125'
            pdf_generation_pattern = r'file\s+"[^"]+\.pdf"\s+generated\s+successfully.*baseline\s+length\s+\'?\d+\'?.*length\s+of\s+the\s+export\s+data\s+generated\s+\'?\d+\'?'
            if re.search(pdf_generation_pattern, log_content, re.IGNORECASE):
                return True

        return False

    async def analyze_log_data_in_chroma_db(self, log_data: AbaScraperModel, metadata_filter: Optional[dict] = None, scenario_groupname: Optional[str] = None, filter_enabled: bool = False) -> List[TestResultModel]:
        """
        Search ChromaDB for log data and retrieve note details.

        This implements Step 3 and 3.1 of the analysis process.

        Args:
            test_result (ABATestResult): Test result to analyze
            log_data (dict):
            {
                'log': '...',
                'scenario': '...',
                'action': '...',
                'type': '...',
            }
            stats (dict, optional): Statistics dictionary to update

        Returns:
            List[TestResultModel]: Result with note details

        Raises:
            Exception: If there is an error searching log data
        """
        async def _return_no_chroma_result():
            logger.warning(f"No chroma result found for metadata_filter {metadata_filter} ")
            result = TestResultModel(
                scenario_groupname=scenario_groupname,
                source='no_chroma_db',
                log=log_data.log or '',
                action=log_data.action or '',
                scenario=log_data.scenario,
                type=log_data.type or '',
                failure_type=1
            )
            return [result]
        try:
            base_result = TestResultModel(
                scenario_groupname=scenario_groupname
            )
            logger.info(f"Analyzing log data in chroma db for {metadata_filter}")
            results = []
            if not log_data:
                logger.warning(f"No log content found for {metadata_filter}, skip search chroma db")
                result = TestResultModel(
                    scenario_groupname=scenario_groupname,
                    source='no_log_data'
                )
                return [result]
            base_result.scenario = log_data.scenario
            # disable filter for now since we have case table in log data
            if await self._check_log_data_no_need_analysis(log_data, filter_enabled):
                result = TestResultModel(
                    scenario_groupname=scenario_groupname,
                    source='Only Action And No Log Content or Image Compare Failure',
                    action=log_data.action or '',
                    type=log_data.type or '',
                    log=log_data.log or '',
                    scenario=log_data.scenario,
                    failure_type=1
                )
                return [result]
            chroma_result = await self.search_chroma_db(log_data, metadata_filter)
            if chroma_result:
                note_id = chroma_result['metadata'].get('note_id') or chroma_result['metadata'].get('concatenated_notes')
                note_result_id = chroma_result['metadata'].get('test_result_id')
                note_build_number = chroma_result['metadata'].get('build_number')
                chroma_log = chroma_result['chroma_log']
                distance = chroma_result['distance']
                if isinstance(distance, list) or isinstance(distance, tuple):
                    distance = distance[0]
                # scenario = chroma_result['metadata'].get('scenario')
                # action = chroma_result['metadata'].get('action')
                # type = chroma_result['metadata'].get('type')
                if chroma_result['match_type'] and chroma_result['match_type'] == 'exact' and distance == 0:
                    source = 'last_failed_history_data'
                    failure_type = 2
                else:
                    if chroma_result['match_type']:
                        source = 'chroma_db' + '_' + chroma_result['match_type']
                    else:
                        source = 'chroma_db'
                    failure_type = 3

                def _should_ignore_chroma_result() -> bool:
                    """
                    Determine if the chroma result should be ignored based on specific patterns.

                    For failure_type 3 (non-exact matches), ignore chroma results if:
                    1. Contains traceback pattern with execution failed and product issue
                    2. Contains assertion error pattern

                    Returns True if the result should be ignored, False otherwise.
                    """
                    if not chroma_log or failure_type != 3:
                        return False

                    chroma_log_lower = chroma_log.lower()

                    # Check for traceback pattern (case-insensitive)
                    # has_traceback = 'traceback (most recent call last)' in chroma_log_lower
                    has_execution_failed = 'execution failed(pass,fail)' in chroma_log_lower
                    # has_product_issue = 'product issue' in chroma_log_lower

                    # Check for assertion error pattern (case-insensitive)
                    has_assertion_error = 'assertionerror' in chroma_log_lower

                    # if action is get_preview_data_data_model return True
                    action = log_data.action or ''
                    need_to_ignore_action = action in ['get_preview_data_data_model']

                    # Return True if either pattern matches (indicating we should ignore the result)
                    return (has_execution_failed or has_assertion_error or need_to_ignore_action)

                should_ignore_result = _should_ignore_chroma_result()
                if not should_ignore_result:
                    logger.info(f"Chroma result found for {metadata_filter}, note ID: {note_id}")
                    note_infos = await self.note_process.construct_note_id_with_note_info(note_id)
                    # note_infos is [(note_id, note_title, ....)]

                    for note_info in note_infos:
                        note_title = note_info[1][0] if note_info else ''
                        result = TestResultModel(
                            scenario_groupname=scenario_groupname,
                            note_id=note_info[0],  # type: ignore
                            note_title=note_title,
                            note_result_id=note_result_id,
                            note_build_number=note_build_number,
                            source=source,
                            scenario=log_data.scenario,
                            type=log_data.type or '',
                            action=log_data.action or '',
                            failure_type=failure_type,
                            chroma_log=chroma_log,
                            distance=distance,
                            log=log_data.log or ''
                        )
                        results.append(result)
                    return results
                else:
                    return await _return_no_chroma_result()
            else:
                return await _return_no_chroma_result()
                # logger.warning(f"No chroma result found for metadata_filter {metadata_filter} ")
                # result = TestResultModel(
                #     scenario_groupname=scenario_groupname,
                #     source='no_chroma_db',
                #     log=log_data.log or '',
                #     action=log_data.action or '',
                #     scenario=log_data.scenario,
                #     type=log_data.type or '',
                #     failure_type=1
                # )
                # return [result]
        except Exception as e:
            logger.error(f"Error searching log data: {str(e)}")
            logger.debug(traceback.format_exc())
            return [TestResultModel(scenario_groupname=scenario_groupname)]

    async def analyze_log_data_in_chroma_db_without_links(self, test_result: ABATestResult, log_data: AbaScraperModel) -> List[TestResultModel]:
        """
        Search ChromaDB for log data and retrieve note details.

        This implements Step 3 and 3.1 of the analysis process.

        Args:
            test_result (ABATestResult): Test result to analyze
            log_data (AbaScraperModel): Log data model containing log, scenario, action

        Returns:
            List[TestResultModel]: Result with note details

        Raises:
            Exception: If there is an error searching log data
        """
        retry = 0
        while retry <= 1:
            try:
                logger.info(f"Analyzing log data in chroma db for {test_result.test_result_id} and test name {test_result.test_name} with retry {retry}")
                if retry == 0:
                    metadata_filter = await self._metadata_filter_by_test_name(str(test_result.test_name))
                else:
                    metadata_filter = None
                result = await self.analyze_log_data_in_chroma_db(log_data, metadata_filter, str(test_result.scenario_groupname))
                return result
            except Exception as e:
                logger.error(f"Error analyzing log data in chroma db: {str(e)}, retry")
                logger.debug(traceback.format_exc())
                retry += 1
        return []

    async def _get_last_failed_build_numbers_from_chroma_db(self, test_result: ABATestResult) -> List[Any]:
        """
        Get last failed history data with caching

        Args:
            test_result: Test result object

        Returns:
            list: result_links or None if not found
        """
        test_result_id = test_result.test_result_id
        # os = test_result.os
        level_id = test_result.level_id
        scenario_groupname = test_result.scenario_groupname

        cache_key = f"{self.cache_key_prefix}_{test_result_id}_{level_id}_{scenario_groupname}_history_data_build_numbers"
        cached = await self.safe_cache_get(cache_key)
        if cached is not None and not self.debug:
            return cached

        try:
            last_failed_history_datas = await get_last_failed_history_data_with_distinct_build_numbers(
                str(test_result.test_name), level_id, str(scenario_groupname), limit=5)  # type: ignore

            if last_failed_history_datas:
                build_numbers = [last_failed_history_data.build_number for last_failed_history_data in last_failed_history_datas]
                if not build_numbers:
                    logger.warning(f"No build numbers found for {test_result.test_result_id}")
                    return []

                await self.safe_cache_set(cache_key, build_numbers, timeout=self.cache_ttl)

                return build_numbers

        except Exception as e:
            logger.error(f"Error getting last failed history data: {str(e)}")

        return []

    async def analyze_log_data_with_last_failed_history_from_chroma_db_models(self, test_result: ABATestResult, log_data: List[AbaScraperModel]) -> List[TestResultModel]:
        """
        Internal method that returns TestResultModel instances.
        """
        # This is the actual implementation - moved to a separate method for clarity
        return await self._analyze_log_data_with_last_failed_history_from_chroma_db_impl(test_result, log_data)

    async def analyze_log_data_with_last_failed_history_from_chroma_db(self, test_result: ABATestResult, log_data: List[AbaScraperModel]) -> List[TestResultModel]:
        """
        Compare log data with last failed history data using similarity check

        Args:
            test_result: Test result object
            log_data: List of current log entries

        Returns:
            List[TestResultModel]: Result with note info if similarity check passes, or fallback to log DB search
        """
        return await self._analyze_log_data_with_last_failed_history_from_chroma_db_impl(test_result, log_data)

    async def _analyze_log_data_with_last_failed_history_from_chroma_db_impl(self, test_result: ABATestResult, log_data: List[AbaScraperModel]) -> List[TestResultModel]:
        """
        Compare log data with last failed history data using similarity check

        Args:
            test_result: Test result object
            log_data: List of current log entries

        Returns:
            List[TestResultModel]: Result with note info if similarity check passes, or fallback to log DB search
        """
        results = []

        # notes here: log_data is a list of dict, we need also check action / logs
        logger.info(f"Analyzing log data with last failed history for {test_result.test_result_id} and test name {test_result.test_name}")
        # Step 1: Get last failed history links
        history_result_links = await self._get_last_failed_build_numbers_from_chroma_db(test_result)
        if not history_result_links:  # no history result found, directly return the base result
            logger.warning(f"No history result links found for {test_result.test_result_id} with test name {test_result.test_name}")
            for log in log_data:
                result = TestResultModel(
                    scenario_groupname=str(test_result.scenario_groupname),
                    log=log.log or '',
                    action=log.action or '',
                    scenario=log.scenario if log else set(),
                    type=log.type or ''
                )
                results.append(result)
            return results
        # add one more steps to do filtering
        # if action is in ['Summary', 'CucumberTest'] then for same scenario, we only keep the ones that is 'Summary' or 'CucumberTest' and remove others

        async def _filter_log_data(log_data: List[AbaScraperModel]) -> List[AbaScraperModel]:
            to_exclude_scenarios = {
                scenario
                for log in log_data
                if log.action in ['Summary', 'CucumberTest']
                for scenario in (log.scenario if isinstance(log.scenario, (list, set)) else [log.scenario])
            }

            def _has_excluded_scenario(log_scenario) -> bool:
                """Check if any scenario in log_scenario is in to_exclude_scenarios"""
                if isinstance(log_scenario, (list, set)):
                    return any(scenario in to_exclude_scenarios for scenario in log_scenario)
                else:
                    return log_scenario in to_exclude_scenarios

            return [
                log for log in log_data
                if log.action in ['Summary', 'CucumberTest'] or not _has_excluded_scenario(log.scenario)
            ]
        filtered_log_data = await _filter_log_data(log_data)
        # Step 2: check all logs with only actions and no log_content
        no_log_content_logs = list(filter(lambda x: (not x.log) or x.log == '', filtered_log_data))

        matched_logs = []
        unmatched_logs = []
        if no_log_content_logs:
            last_failed_results = await self.get_last_failed_history_data_with_log_data(str(test_result.test_name), test_result.level_id, str(test_result.scenario_groupname), limit=5)  # type: ignore
            # Track which logs were matched to avoid processing them again
            for log in no_log_content_logs:
                for last_failed_result, history_logs in last_failed_results:
                    # history_log_data is a list
                    similarity_check_result = await asyncio.gather(*[self._compare_actions_fn(log, history_log) for history_log in history_logs if not history_log.log])
                    if any(result == 'PASS' for result in similarity_check_result):
                        matched_logs.append(log)
                        note_id = last_failed_result.concatenated_notes
                        note_info = await self.note_process.construct_note_id_with_note_info(str(note_id))

                        for note in note_info:
                            result = TestResultModel(
                                scenario_groupname=str(test_result.scenario_groupname),
                                log=log.log or '',
                                action=log.action or '',
                                scenario=log.scenario if log else set(),
                                type=log.type or '',
                                source='last_failed_history_data',
                                failure_type=2,
                                last_failed_build_number=str(last_failed_result.build_number),
                                note_id=note[0],  # type: ignore
                                note_title=note[1][0],
                                note_build_number=str(last_failed_result.build_number),
                                note_result_id=last_failed_result.test_result_id,  # type: ignore
                                last_failed_result_id=last_failed_result.test_result_id  # type: ignore
                            )
                            results.append(result)

                        break
                else:
                    unmatched_logs.append(log)

        # Step3: check all logs with log_content and unmatched action-only logs
        has_log_content_logs = list(filter(lambda x: x.log, filtered_log_data))
        has_log_content_logs.extend(unmatched_logs)

        if has_log_content_logs:
            metadata_filter = await self._metadata_filter_by_and(
                await self._metadata_filter_by_build_number(*history_result_links),
                await self._metadata_filter_by_test_name(str(test_result.test_name))
            )
            tasks = [self.analyze_log_data_in_chroma_db(log, metadata_filter, str(test_result.scenario_groupname), filter_enabled=False) for log in has_log_content_logs]
            chroma_results = await asyncio.gather(*tasks)
            chroma_results = sum(chroma_results, [])

            # Flatten the results since each analyze_log_data_in_chroma_db returns a list
            # should also check the failure_type of the result
            results.extend(chroma_results)
        return results


if __name__ == '__main__':
    async def test():
        # 2255026 -> all data has log content
        # 2254906 > has action with no log content - MD update  need rechecking
        chroma_process = ChromaProcess(debug=True)
        test_result = await ABATestResult.objects.aget(test_result_id=2728145)
        # await chroma_process.save_log_to_chroma([test_result])
        log_data = await chroma_process.get_log_data_by_link(test_result.result_link)
        results = await chroma_process.analyze_log_data_with_last_failed_history_from_chroma_db(test_result, log_data)
        print(results)

    asyncio.run(test())
