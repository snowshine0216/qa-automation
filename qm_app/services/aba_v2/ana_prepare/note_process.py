import asyncio
import sys
from pathlib import Path
import traceback
from typing import Callable, List, Tuple
from asgiref.sync import sync_to_async

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
from qm_app.services.aba_v2.aba_models.statistics import Statistics
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set
from qm_app.services.jira_service.jira_service import JiraService
from qm_app.utils.logger import app_logger as logger
from qm_app.models.aba_models import ABALUAnalysis, ABATestResult
from qm_app.services.db_service.db_operation import bulk_update_or_create


class NoteProcess:
    def __init__(self, cache_ttl=72000, cache_key_prefix='note_process_v1'):
        self.cache_ttl = cache_ttl
        self.cache_key_prefix = cache_key_prefix
        self.jira_service = JiraService()
        self.safe_cache_get = sync_to_async(safe_cache_get)
        self.safe_cache_set = sync_to_async(safe_cache_set)

    def is_jira_note_id(self, note_id: str) -> bool:
        """
        Determine if a note_id is a JIRA issue key based on format.
        JIRA issue keys typically contain hyphens (e.g., BL-631, PROJECT-123).
        Rally issue keys typically don't contain hyphens (e.g., DE311538, US608903).
        Args:
            note_id: The note ID to check

        Returns:
            bool: True if it's a JIRA issue key, False if it's a Rally issue key
        """
        return '-' in note_id.strip()

    async def get_note_data(self, note_id: str) -> dict:
        """
        Unified async method to get note data (Rally or JIRA) with Redis cache.
        Automatically determines whether it's a Rally or JIRA issue based on format.
        """
        try:
            cache_key = f"{self.cache_key_prefix}_note_data_{note_id}"
            cached_result = await self.safe_cache_get(cache_key)
            if cached_result:
                return cached_result

            # Determine if it's JIRA or Rally and fetch accordingly
            if self.is_jira_note_id(note_id):
                # JIRA issue format (e.g., BL-631, PROJECT-123)
                jira_issue = await self.jira_service.get_issue_data_async(note_id)
                if jira_issue:
                    title = jira_issue.summary[:255] if jira_issue.summary else ''
                    result = {'jira_id': note_id, 'title': title}
                else:
                    result = {'jira_id': note_id, 'title': ''}
            else:
                # Rally issue format (e.g., DE311538, US608903)
                # title, _ = await sync_to_async(self.rally_scraper.get_rally_title_description)(note_id)
                result = {'rally_id': note_id, 'title': 'unknown'}

            await self.safe_cache_set(cache_key, result, timeout=self.cache_ttl)
            return result
        except Exception as e:
            logger.error(f"Error fetching note data for {note_id}: {str(e)}")
            # Return appropriate format based on note type
            if self.is_jira_note_id(note_id):
                return {'jira_id': note_id, 'title': ''}
            else:
                return {'rally_id': note_id, 'title': ''}

    @sync_to_async
    def save_notes_to_aba_lu_analysis(self, note_data_list: List[dict]) -> Statistics:
        """
        Save note data to ABALUAnalysis table using bulk_update_or_create.
        Handles rally_id containing ',' by splitting and saving each as a separate note_id.

        Args:
            note_data_list: List of dictionaries containing rally_id and title

        Returns:
            List[Tuple[note_id, note_title]]: All saved note_id and note_title pairs
        """
        if not note_data_list:
            return Statistics(created_count=0, updated_count=0, failed_count=0, error_message=[], failed_items=[])

        objects_data = []
        saved_notes = []
        no_title_notes = []
        for note_data in note_data_list:
            note_ids = note_data.get('jira_id', '') or note_data.get('rally_id', '')
            title = note_data.get('title', '')
            if note_ids:
                for note_id in [rid.strip() for rid in note_ids.split(',') if rid.strip()]:
                    objects_data.append((note_id, {'note_title': title}))
                    saved_notes.append((note_id, title))
                    if not title:
                        no_title_notes.append(note_id)

        if not objects_data:
            logger.warning("No valid note data to save")
            return Statistics(created_count=0, updated_count=0, failed_count=0, error_message=[], failed_items=[])
        logger.info(f"Saving {len(objects_data)} notes to ABALUAnalysis")

        try:
            created, updated = bulk_update_or_create(
                model=ABALUAnalysis,
                objects_data=objects_data,
                id_field='note_id',
                batch_size=1000
            )
            logger.info(f"Saved notes to ABALUAnalysis: created={created}, updated={updated}")
            return Statistics(created_count=created, updated_count=updated, failed_items=no_title_notes, error_message=["No title notes"], failed_count=len(no_title_notes))
        except Exception as e:
            logger.error(f"Error saving notes to ABALUAnalysis: {str(e)}")
            return Statistics(failed_count=len(objects_data), error_message=[str(e)], failed_items=objects_data)

    async def get_note_info_from_aba_lu_analysis(self, note_id: str) -> List[Tuple[str, int, str]]:
        """
        Get note info (title, category_id, reason) for one or more note_ids (comma separated).
        Optimized to run Rally data fetching in parallel and save notes in bulk.

        Args:
            note_id (str): Note ID(s), can be comma separated
        Returns:
            List[Tuple[note_title, category_id, reason]]
        """
        note_ids = [nid.strip() for nid in note_id.split(',') if nid.strip()]

        # Step 1: Query database and cache for all note_ids (sequential for better DB performance)
        db_results = {}
        missing_note_ids = set()

        for nid in note_ids:
            nid = nid.strip()
            logger.info(f"Querying PostgreSQL for note ID: {nid}")
            cache_key = f"{self.cache_key_prefix}_note_info_{nid}"
            cached_result = await self.safe_cache_get(cache_key)

            if cached_result:
                db_results[nid] = (cached_result.get('note_title'), cached_result.get('category_id'), cached_result.get('reason'))
                continue

            # Query database
            note_info = await sync_to_async(
                lambda nid=nid: ABALUAnalysis.objects.filter(note_id=nid)
                .exclude(note_title='')
                .exclude(note_title__isnull=True)
                .values_list('note_title', 'category_id', 'reason')
                .first()
            )()

            if note_info:
                # Cache the database result
                await self.safe_cache_set(cache_key, {
                    'note_title': note_info[0],
                    'category_id': note_info[1],
                    'reason': note_info[2]
                }, timeout=self.cache_ttl)
                db_results[nid] = note_info
            else:
                # Mark as missing for Rally data fetch
                missing_note_ids.add(nid)

        # Step 2: Fetch external data (Rally/JIRA) in parallel for missing note_ids
        external_results = {}
        if missing_note_ids:
            logger.info(f"Fetching external data in parallel for {len(missing_note_ids)} missing note_ids")

            async def get_external_data_for_note(nid):
                """Helper to fetch external data for a single note_id (Rally or JIRA based on format)"""
                # Use unified function to get note data
                source = 'jira' if self.is_jira_note_id(nid) else 'rally'
                logger.info(f"Fetching {source} data for note_id: {nid}")
                note_data = await self.get_note_data(nid)
                title = note_data.get('title', '')
                return nid, title, source

            # Run external data fetching in parallel
            external_tasks = [get_external_data_for_note(nid) for nid in missing_note_ids]
            external_responses = await asyncio.gather(*external_tasks, return_exceptions=True)

            # Process external responses
            notes_to_save = []
            for response in external_responses:
                if isinstance(response, Exception):
                    logger.error(f"Error fetching external data: {str(response)}")
                    continue

                nid, title, source = response
                external_results[nid] = title

                # Prepare for bulk save if title exists
                if title:
                    # Use rally_id field for both Rally and JIRA data for compatibility
                    notes_to_save.append({'rally_id': nid, 'title': title})
                    logger.info(f"Found {source} data for {nid}: {title[:50]}...")

            # Step 3: Bulk save notes to database
            if notes_to_save:
                logger.info(f"Bulk saving {len(notes_to_save)} notes to ABA LU Analysis")
                try:
                    await self.save_notes_to_aba_lu_analysis(notes_to_save)
                    logger.info(f"Successfully bulk saved {len(notes_to_save)} notes")
                except Exception as e:
                    logger.error(f"Error bulk saving notes: {str(e)}")

        # Step 4: Compile final results in the same order as input note_ids
        final_results = []
        for nid in note_ids:
            if nid in db_results:
                # Found in database/cache
                final_results.append(db_results[nid])
            elif nid in external_results:
                # Found in external data (Rally or JIRA)
                title = external_results[nid]
                if title:
                    final_results.append((title, None, None))
                else:
                    final_results.append((None, None, None))
            else:
                # Not found anywhere
                final_results.append((None, None, None))

        logger.info(f"Completed note info retrieval for {len(note_ids)} note_ids: {len([r for r in final_results if r[0]])} found")
        return final_results

    async def construct_note_id_with_note_info(self, note_id: str) -> List[Tuple[str, Tuple[str, int, str]]]:
        """
        Construct note id with note info
        """
        note_infos = await self.get_note_info_from_aba_lu_analysis(note_id)
        note_id_list = [nid.strip() for nid in note_id.split(',') if nid.strip()]
        return list(zip(note_id_list, note_infos))

    async def save_notes_to_db(self, test_results: List[ABATestResult], get_notes_func: Callable, save_notes_func: Callable):
        """
        Process external content (Rally/JIRA) for test results

        Args:
            test_results: List of test results with external content to process
            get_notes_func: Function to get note data (supports both Rally and JIRA)
            save_notes_func: Function to save note data

        Returns:
            Statistics: Processing statistics including counts and errors
        """
        assert test_results, "test_results is empty"

        def get_concatenated_notes() -> List[str]:
            def process_test_result(test_result) -> set:
                result = set()
                note_id = test_result.concatenated_notes
                if note_id:  # Check if note_id is not None or empty
                    if ',' in note_id:
                        filtered_notes = [note_id.strip() for note_id in note_id.split(',')]
                        result.update(filtered_notes)
                    else:
                        result.add(note_id.strip())
                return result

            # Process all test results and collect unique note IDs
            all_sets = [process_test_result(test_result) for test_result in test_results if test_result.concatenated_notes != '']
            # Filter out empty sets and union them
            non_empty_sets = [s for s in all_sets if s]
            if non_empty_sets:
                return list(set.union(*non_empty_sets))
            else:
                return []

        note_ids = get_concatenated_notes()
        note_ids_non_empty = [nid for nid in note_ids if nid != '']
        if not note_ids_non_empty:
            logger.info("No new notes to process")
            return Statistics(created_count=0, updated_count=0, failed_count=0, error_message=[], failed_items=[])

        # Separate Rally and JIRA note IDs for logging
        rally_notes = [nid for nid in note_ids if not self.is_jira_note_id(nid) and nid != '']
        jira_notes = [nid for nid in note_ids if self.is_jira_note_id(nid) and nid != '']
        logger.info(f"Processing {len(note_ids)} notes: {len(rally_notes)} Rally notes, {len(jira_notes)} JIRA notes")

        get_all_note_id_tasks = [get_notes_func(note_id) for note_id in note_ids]
        all_notes = await asyncio.gather(*get_all_note_id_tasks)
        # Return the processing statistics
        statistics = await save_notes_func(all_notes)
        return statistics

    async def get_last_fail_record_contain_notes(self, test_name: str) -> List[Tuple[str, str, str, int]]:
        """
        Get the last failure record(s) that contains notes for a test.
        If concatenated_notes contains ',', return all note_ids as separate tuples.
        Returns:
            List[Tuple[note_id, note_title, note_build_number, note_result_id]]
        """
        logger.info(f"Searching for last failure record with notes for test: {test_name}")
        try:
            last_record = await sync_to_async(
                lambda: ABATestResult.objects.filter(
                    test_name=test_name,
                    concatenated_notes__isnull=False,
                ).exclude(concatenated_notes='').order_by('-build_number').first()
            )()
            if last_record:
                note_id = last_record.concatenated_notes
                note_build_number = last_record.build_number
                note_result_id = last_record.test_result_id
                note_infos = await self.get_note_info_from_aba_lu_analysis(note_id)
                results = []
                for idx, nid in enumerate([nid.strip() for nid in note_id.split(',') if nid.strip()]):
                    note_title, _, _ = note_infos[idx] if idx < len(note_infos) else (None, None, None)
                    results.append((nid, note_title, note_build_number, note_result_id))
                return results
            else:
                logger.info(f"No failure record with notes found for {test_name}")
            return []
        except Exception as e:
            logger.error(f"Error getting last fail record: {str(e)}")
            logger.debug(traceback.format_exc())
            return []


if __name__ == "__main__":
    # Test with mixed Rally and JIRA note IDs
    test_note_ids = """QAC-208, BT-3659"""

    print("Testing NoteProcess with mixed Rally and JIRA note IDs...")
    asyncio.run(NoteProcess().get_note_info_from_aba_lu_analysis(test_note_ids))
